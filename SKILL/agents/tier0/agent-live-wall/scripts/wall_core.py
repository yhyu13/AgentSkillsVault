"""Core state, validation, redaction and summary logic for agent-live-wall.

Standard library only (Python 3.9+). No network calls, no external assets.
"""
from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import math
import os
import re
import tempfile
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

AGENT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
MEDIA_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
ALLOWED_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
STATUSES = ("working", "blocked", "queued", "done")
ACTIVE_STATUSES = ("working", "blocked", "queued")

MAX_AGENT_JSON_BYTES = 64 * 1024
MAX_MEDIA_BYTES = 5 * 1024 * 1024
MAX_ACTIVITY_CHARS = 600
MAX_TEXT_CHARS = 120
MAX_COUNTER = 1_000_000
MEDIA_GRACE_SECONDS = 60.0
WINDOWS_RESERVED_NAMES = {
    "con", "prn", "aux", "nul",
    *("com%d" % i for i in range(1, 10)),
    *("lpt%d" % i for i in range(1, 10)),
}

REDACT_PATTERNS: List[Tuple[re.Pattern, Any]] = [
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.S,
        ),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{16,}"), "[REDACTED_KEY]"),
    (
        re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
        "[REDACTED_TOKEN]",
    ),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "[REDACTED_KEY]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "[REDACTED_TOKEN]"),
    (re.compile(r"(?i)\bbearer\s+[^\s\"',;]+"), "[REDACTED_BEARER]"),
    (
        re.compile(
            r"(?i)\b(api[_-]?key|access[_-]?token|secret|password|passwd|authorization)\s*[:=]\s*[\"']?(?!\[REDACTED)[^\s\"',;]{6,}[\"']?"
        ),
        r"\1=[REDACTED]",
    ),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(value: Any) -> Optional[float]:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    try:
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except (ValueError, OverflowError, OSError):
        return None


def redact_text(value: str) -> Tuple[str, int]:
    out = value
    total = 0
    for pattern, replacement in REDACT_PATTERNS:
        out, count = pattern.subn(replacement, out)
        total += count
    return out, total


def clean_text(value: Any, *, field: str, max_chars: int, strict: bool = True) -> Tuple[str, int]:
    if not isinstance(value, str):
        if strict:
            raise ValueError(f"{field} must be a string")
        return "", 0
    text = value.replace("\r\n", "\n").replace("\r", "\n")
    text = "".join(ch for ch in text if ch in ("\n", "\t") or unicodedata.category(ch) != "Cc")
    text = text.strip()
    text, redactions = redact_text(text)
    unmatched = re.search(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", text)
    if unmatched:
        text = text[: unmatched.start()] + "[REDACTED_PRIVATE_KEY]"
        redactions += 1
    if len(text) > max_chars:
        if strict:
            raise ValueError(f"{field} exceeds {max_chars} characters")
        text = text[: max_chars - 1] + "…"
    return text, redactions


def _is_reserved_windows_name(value: str) -> bool:
    return value.split(".", 1)[0].lower() in WINDOWS_RESERVED_NAMES


def validate_agent_id(agent_id: Any) -> str:
    if not isinstance(agent_id, str) or not AGENT_ID_RE.match(agent_id):
        raise ValueError(
            "agent id must match ^[a-z0-9][a-z0-9_-]{0,47}$ (lowercase, digits, _ or -)"
        )
    if _is_reserved_windows_name(agent_id):
        raise ValueError("agent id uses a reserved Windows device name")
    return agent_id


def validate_media_name(name: Any) -> str:
    if not isinstance(name, str) or not MEDIA_NAME_RE.match(name):
        raise ValueError("media name must be a plain file name")
    if name.endswith((".", " ")) or _is_reserved_windows_name(name):
        raise ValueError("media name is not a safe file name")
    if Path(name).suffix.lower() not in ALLOWED_MEDIA_EXTS:
        raise ValueError("media extension is not allowed")
    return name


def validate_counter(value: Any, *, field: str, strict: bool = True) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        if strict:
            raise ValueError(f"{field} must be a non-negative integer")
        return 0
    if value < 0 or value > MAX_COUNTER:
        if strict:
            raise ValueError(f"{field} must be between 0 and {MAX_COUNTER}")
        return 0
    return value


def normalize_agent(
    raw: Dict[str, Any],
    *,
    strict: bool = True,
    expected_id: Optional[str] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Validate and normalize one agent record. Returns (record, warnings)."""
    warnings: List[str] = []
    if not isinstance(raw, dict):
        raise ValueError("agent record must be a JSON object")

    agent_id = raw.get("id", expected_id)
    if expected_id is not None and agent_id != expected_id:
        raise ValueError("id must match the state file name")
    agent_id = validate_agent_id(agent_id)

    status = raw.get("status", "queued")
    if not isinstance(status, str) or status.lower() not in STATUSES:
        if strict:
            raise ValueError("status must be one of: " + ", ".join(STATUSES))
        warnings.append("invalid status, using queued")
        status = "queued"
    status = status.lower()

    redactions = 0
    fields: Dict[str, Any] = {"id": agent_id, "status": status}

    defaults = {"name": agent_id, "model": "", "role": "", "activity": "", "job": ""}
    limits = {
        "name": 80,
        "model": MAX_TEXT_CHARS,
        "role": MAX_TEXT_CHARS,
        "activity": MAX_ACTIVITY_CHARS,
        "job": 160,
    }
    for key, default in defaults.items():
        value = raw.get(key, default)
        text, count = clean_text(
            value, field=key, max_chars=limits[key], strict=strict
        )
        redactions += count
        fields[key] = text or (default if key == "name" else "")

    for key in ("jobs_started", "jobs_finished"):
        value = raw.get(key, 0)
        if strict:
            fields[key] = validate_counter(value, field=key, strict=True)
        elif (
            isinstance(value, bool)
            or not isinstance(value, int)
            or value < 0
            or value > MAX_COUNTER
        ):
            warnings.append("invalid " + key + ", using 0")
            fields[key] = 0
        else:
            fields[key] = value

    updated_at = raw.get("updated_at")
    if not isinstance(updated_at, str) or parse_ts(updated_at) is None:
        if strict:
            raise ValueError("updated_at must be an ISO-8601 timestamp")
        warnings.append("invalid updated_at")
        fields["updated_at"] = None
    else:
        fields["updated_at"] = updated_at.strip()

    image = raw.get("image")
    if image in (None, ""):
        fields["image"] = None
    else:
        try:
            fields["image"] = validate_media_name(image)
        except ValueError:
            if strict:
                raise
            warnings.append("invalid image name ignored")
            fields["image"] = None

    stored = raw.get("redactions", 0)
    if isinstance(stored, bool) or not isinstance(stored, int) or stored < 0 or stored > MAX_COUNTER:
        stored = 0
    fields["redactions"] = stored + redactions
    return fields, warnings


def _contains(parent: Path, child: Path) -> bool:
    try:
        parent_s = os.path.normcase(str(parent.resolve()))
        child_s = os.path.normcase(str(child.resolve()))
        return os.path.commonpath([parent_s, child_s]) == parent_s
    except (ValueError, OSError):
        return False


def media_path(state_dir: Path, name: str) -> Optional[Path]:
    try:
        validate_media_name(name)
    except ValueError:
        return None
    state_root = Path(state_dir).resolve()
    media_dir = (state_root / "media").resolve()
    if media_dir == state_root or not _contains(state_root, media_dir):
        return None
    target = (media_dir / name).resolve()
    if not _contains(media_dir, target) or not _contains(state_root, target):
        return None
    if not target.is_file():
        return None
    try:
        if target.stat().st_size > MAX_MEDIA_BYTES:
            return None
    except OSError:
        return None
    return target


def magic_matches(ext: str, head: bytes) -> bool:
    ext = ext.lower()
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == ".gif":
        return head.startswith((b"GIF87a", b"GIF89a"))
    if ext == ".webp":
        return len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    return False


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def atomic_write_json(path: Path, data: Dict[str, Any]) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    atomic_write_bytes(path, payload.encode("utf-8"))


def publish_media_info(
    state_dir: Path,
    source_path: Path,
    *,
    max_bytes: int = MAX_MEDIA_BYTES,
) -> Tuple[str, bool]:
    """Copy a validated image into state/media/. Returns (name, created)."""
    source = Path(source_path)
    if not source.is_file():
        raise ValueError("image file not found")
    ext = source.suffix.lower()
    if ext not in ALLOWED_MEDIA_EXTS:
        raise ValueError("unsupported image extension")
    try:
        with source.open("rb") as handle:
            data = handle.read(max_bytes + 1)
    except OSError as exc:
        raise ValueError("cannot read image file: %s" % exc)
    if len(data) > max_bytes:
        raise ValueError("image file too large")
    if not magic_matches(ext, data[:16]):
        raise ValueError("image bytes do not match extension")
    digest = hashlib.sha256(data).hexdigest()[:16]
    stem = re.sub(r"[^A-Za-z0-9_-]", "-", source.stem)[:40].strip("-") or "image"
    name = f"{stem}-{digest}{ext}"
    state_root = Path(state_dir).resolve()
    raw_media = state_root / "media"
    if raw_media.exists() or raw_media.is_symlink():
        media_dir = raw_media.resolve()
        if media_dir == state_root or not _contains(state_root, media_dir) or not media_dir.is_dir():
            raise ValueError("media directory escapes the state directory")
    else:
        raw_media.mkdir(parents=True, exist_ok=True)
        media_dir = raw_media.resolve()
        if media_dir == state_root or not _contains(state_root, media_dir):
            raise ValueError("media directory escapes the state directory")
    target = (media_dir / name).resolve()
    if not _contains(media_dir, target) or not _contains(state_root, target):
        raise ValueError("media target escapes the state directory")
    if target.exists():
        return name, False
    atomic_write_bytes(target, data)
    return name, True


def publish_media(
    state_dir: Path,
    source_path: Path,
    *,
    max_bytes: int = MAX_MEDIA_BYTES,
) -> str:
    name, _ = publish_media_info(state_dir, source_path, max_bytes=max_bytes)
    return name


def validate_stale_after(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("stale_after must be a finite positive number")
    if not math.isfinite(number) or number <= 0:
        raise ValueError("stale_after must be a finite positive number")
    return number


def safe_subdir(state_dir: Path, name: str, *, create: bool = False) -> Optional[Path]:
    state_root = Path(state_dir).resolve()
    raw = state_root / name
    if raw.exists() or raw.is_symlink():
        target = raw.resolve()
        if target == state_root or not _contains(state_root, target) or not target.is_dir():
            raise ValueError("%s directory escapes the state directory" % name)
        return target
    if not create:
        return None
    raw.mkdir(parents=True, exist_ok=True)
    target = raw.resolve()
    if target == state_root or not _contains(state_root, target) or not target.is_dir():
        raise ValueError("%s directory escapes the state directory" % name)
    return target


def referenced_media(state_dir: Path) -> set:
    """Return media names referenced by valid agent records."""
    names = set()
    try:
        agents_dir = safe_subdir(state_dir, "agents")
    except ValueError:
        return names
    if agents_dir is None:
        return names
    for path in sorted(agents_dir.glob("*.json")):
        if path.name.startswith("."):
            continue
        try:
            if path.is_symlink():
                continue
            if not _contains(agents_dir, path.resolve()):
                continue
            if path.stat().st_size > MAX_AGENT_JSON_BYTES:
                continue
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if not isinstance(raw, dict):
                continue
            name = raw.get("image")
            if isinstance(name, str):
                try:
                    names.add(validate_media_name(name))
                except ValueError:
                    pass
        except Exception:
            continue
    return names


def prune_media(
    state_dir: Path,
    *,
    keep: Optional[List[str]] = None,
    min_age_seconds: float = MEDIA_GRACE_SECONDS,
    now: Optional[float] = None,
) -> List[str]:
    """Delete unreferenced media files older than the grace period."""
    state_root = Path(state_dir).resolve()
    media_dir = (state_root / "media").resolve()
    if media_dir == state_root or not _contains(state_root, media_dir) or not media_dir.is_dir():
        return []
    referenced = referenced_media(state_root)
    if keep:
        for name in keep:
            if isinstance(name, str):
                try:
                    referenced.add(validate_media_name(name))
                except ValueError:
                    pass
    now_ts = time.time() if now is None else float(now)
    removed: List[str] = []
    for path in sorted(media_dir.iterdir()):
        if not path.is_file():
            continue
        name = path.name
        if name in referenced:
            continue
        try:
            validate_media_name(name)
            stat = path.stat()
        except (ValueError, OSError):
            continue
        if now_ts - stat.st_mtime < min_age_seconds:
            continue
        try:
            path.unlink()
            removed.append(name)
        except OSError:
            pass
    return removed


@contextlib.contextmanager
def file_lock(path: Path, timeout: float = 10.0):
    """Cross-platform advisory lock for read-modify-write updates."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("lock file must not be a symlink")
    flags = os.O_RDWR | os.O_CREAT
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(str(path), flags, 0o600)
    except OSError as exc:
        raise ValueError("cannot open lock file safely: %s" % exc)
    handle = os.fdopen(fd, "r+b")
    try:
        if path.is_symlink():
            raise ValueError("lock file must not be a symlink")
        st_path = os.stat(path, follow_symlinks=False)
        st_fd = os.fstat(handle.fileno())
        if getattr(st_path, "st_ino", 0) and getattr(st_fd, "st_ino", 0):
            if st_path.st_ino != st_fd.st_ino or getattr(st_path, "st_dev", 0) != getattr(st_fd, "st_dev", 0):
                raise ValueError("lock file changed during open")
    except Exception:
        handle.close()
        raise
    locked = False
    try:
        if os.name == "nt":
            import msvcrt

            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            deadline = time.time() + timeout
            while True:
                try:
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                    break
                except OSError:
                    if time.time() >= deadline:
                        raise TimeoutError("could not acquire lock: %s" % path)
                    time.sleep(0.02)
        else:
            import fcntl

            deadline = time.time() + timeout
            while True:
                try:
                    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EAGAIN, errno.EACCES):
                        raise
                    if time.time() >= deadline:
                        raise TimeoutError("could not acquire lock: %s" % path)
                    time.sleep(0.02)
        yield
    finally:
        if locked:
            try:
                if os.name == "nt":
                    import msvcrt

                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        handle.close()


def load_state(
    state_dir: Path,
    *,
    stale_after: float = 120.0,
    now: Optional[float] = None,
) -> Dict[str, Any]:
    stale_after = validate_stale_after(stale_after)
    state_dir = Path(state_dir)
    errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []
    agents: List[Dict[str, Any]] = []
    agents_dir = None
    try:
        agents_dir = safe_subdir(state_dir, "agents")
    except ValueError as exc:
        errors.append({"file": "agents/", "error": str(exc)[:200]})

    if agents_dir is not None:
        for path in sorted(agents_dir.glob("*.json")):
            if path.name.startswith("."):
                continue
            try:
                if path.is_symlink():
                    raise ValueError("symlinked agent record rejected")
                if not _contains(agents_dir, path.resolve()):
                    raise ValueError("agent record escapes agents directory")
                if path.stat().st_size > MAX_AGENT_JSON_BYTES:
                    raise ValueError("agent JSON exceeds size limit")
                raw = json.loads(path.read_text(encoding="utf-8-sig"))
                if not isinstance(raw, dict):
                    raise ValueError("agent record must be a JSON object")
                stem = path.stem
                validate_agent_id(stem)
                if "id" in raw and raw.get("id") != stem:
                    raise ValueError("id must match the state file name")
                raw = dict(raw)
                raw["id"] = stem
                record, agent_warnings = normalize_agent(
                    raw, strict=False, expected_id=stem
                )
                for message in agent_warnings:
                    warnings.append({"file": path.name, "warning": message})
                agents.append(record)
            except Exception as exc:  # noqa: BLE001 - surface every bad file
                errors.append({"file": path.name, "error": str(exc)[:200]})

    now_ts = time.time() if now is None else float(now)
    for agent in agents:
        ts = parse_ts(agent.get("updated_at"))
        age = None if ts is None else max(0.0, now_ts - ts)
        agent["age_seconds"] = None if age is None else round(age, 1)
        active = agent["status"] in ACTIVE_STATUSES
        stale = bool(active and (age is None or age > stale_after))
        agent["stale"] = stale
        agent["effective_status"] = "stale" if stale else agent["status"]

    agents.sort(key=lambda item: item["id"])
    summary = {
        "agents_total": len(agents),
        "working_now": sum(
            1 for a in agents if a["effective_status"] == "working"
        ),
        "blocked": sum(
            1 for a in agents if a["effective_status"] == "blocked"
        ),
        "queued": sum(
            1 for a in agents if a["effective_status"] == "queued"
        ),
        "done": sum(1 for a in agents if a["status"] == "done"),
        "stale": sum(1 for a in agents if a["stale"]),
        "jobs_started": sum(a["jobs_started"] for a in agents),
        "jobs_finished": sum(a["jobs_finished"] for a in agents),
        "errors": len(errors),
    }
    return {
        "generated_at": utc_now(),
        "stale_after_seconds": stale_after,
        "summary": summary,
        "agents": agents,
        "errors": errors,
        "warnings": warnings,
    }


def escape_md_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    text = text.replace("\r", " ").replace("\n", " ")
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    out = []
    for ch in text:
        if ch in "\\" + chr(96) + "*_[]()!|":
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out).strip()


def state_to_markdown(state: Dict[str, Any]) -> str:
    s = state["summary"]
    lines = [
        "# Agent Live Wall Digest",
        "",
        f"- Generated: {state.get('generated_at', '')}",
        f"- Working now: {s['working_now']} / {s['agents_total']} agents",
        f"- Jobs finished: {s['jobs_finished']} of {s['jobs_started']} started",
        f"- Blocked: {s['blocked']} · Queued: {s['queued']} · Done: {s['done']} · Stale: {s['stale']} · Errors: {s['errors']}",
        "",
        "| Agent | Effective status | Model | Activity | Image | Age | Started | Finished |",
        "|---|---|---|---|---|---|---:|---:|",
    ]
    for a in state["agents"]:
        age = "unknown" if a["age_seconds"] is None else f"{a['age_seconds']:.0f}s"
        lines.append(
            "| "
            + " | ".join(
                [
                    escape_md_cell(a["id"]),
                    escape_md_cell(a["effective_status"]),
                    escape_md_cell(a["model"]),
                    escape_md_cell(a["activity"]),
                    escape_md_cell(a["image"] or "-"),
                    escape_md_cell(age),
                    str(a["jobs_started"]),
                    str(a["jobs_finished"]),
                ]
            )
            + " |"
        )
    if state.get("errors"):
        lines += ["", "## State file errors", ""]
        for err in state["errors"]:
            lines.append(
                f"- {escape_md_cell(err.get('file'))}: {escape_md_cell(err.get('error'))}"
            )
    if state.get("warnings"):
        lines += ["", "## Warnings", ""]
        for warn in state["warnings"]:
            lines.append(
                f"- {escape_md_cell(warn.get('file'))}: {escape_md_cell(warn.get('warning'))}"
            )
    return "\n".join(lines) + "\n"


def is_loopback_host(host: str) -> bool:
    if not isinstance(host, str):
        return False
    value = host.strip().lower().strip("[]").rstrip(".")
    if value == "localhost":
        return True
    try:
        import ipaddress

        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False
