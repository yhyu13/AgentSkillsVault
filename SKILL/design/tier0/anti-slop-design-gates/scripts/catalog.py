#!/usr/bin/env python3
"""Catalog loader, integrity checks, brief -> job/theme matching for anti-slop-design-gates."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent

sys.dont_write_bytecode = True
DATA = ROOT / "data"
CATALOG_PATH = DATA / "catalog.json"
MANIFEST_PATH = DATA / "manifest.json"
SCHEMA = 1
TOOL_VERSION = "1.0.0"

JOB_SLUGS = ("subscribe", "book", "visit", "attend", "buy", "try", "sign-up", "hire", "join", "listen")
GENRE_SLUGS = ("atmospheric", "editorial", "modern-minimal", "playful")
AXIS_NAMES = ["Philosophy", "Hierarchy", "Execution", "Specificity", "Restraint", "Variety"]
GATE_TIERS = {"Floor", "Reflex", "Ledger"}
CLASS_RE = re.compile(r"^(?:M|R|J)(?:/(?:M|R|J))*$")
THEME_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


class CatalogError(ValueError):
    """Raised when the snapshot is corrupt or a request cannot be grounded in it."""


def normalize(text: str) -> str:
    value = unicodedata.normalize("NFKC", text or "")
    value = value.casefold()
    return re.sub(r"\s+", " ", value).strip()


def ascii_tokens(text: str) -> list:
    return re.findall(r"[a-z0-9]+(?:[-_][a-z0-9]+)*", normalize(text).replace("'", ""))


def phrase_in(haystack_norm: str, phrase: str) -> bool:
    needle = normalize(phrase)
    if not needle:
        return False
    if re.fullmatch(r"[a-z0-9 -]+", needle):
        pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
        return re.search(pattern, haystack_norm) is not None
    return needle in haystack_norm


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def _read_json(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise CatalogError("cannot read %s: %s" % (path, exc)) from exc
    except UnicodeDecodeError as exc:
        raise CatalogError("invalid UTF-8 in %s: %s" % (path, exc)) from exc
    except json.JSONDecodeError as exc:
        raise CatalogError("invalid JSON in %s: %s" % (path, exc)) from exc


def load_manifest(root: Path = ROOT) -> dict:
    manifest = _read_json(Path(root) / "data" / "manifest.json")
    if not isinstance(manifest, dict) or manifest.get("schema") != SCHEMA:
        raise CatalogError("manifest schema must be %d" % SCHEMA)
    for key in ("snapshot_date", "upstream_commit", "catalog_sha256", "catalog_bytes", "counts"):
        if key not in manifest:
            raise CatalogError("manifest missing key: %s" % key)
    for key in ("snapshot_date", "upstream_commit", "catalog_sha256"):
        if not isinstance(manifest.get(key), str) or not manifest[key].strip():
            raise CatalogError("manifest %s must be a non-empty string" % key)
    if type(manifest.get("catalog_bytes")) is not int or manifest["catalog_bytes"] <= 0:
        raise CatalogError("manifest catalog_bytes must be a positive integer")
    counts = manifest.get("counts")
    if not isinstance(counts, dict):
        raise CatalogError("manifest counts must be an object")
    if not all(isinstance(key, str) and type(value) is int for key, value in counts.items()):
        raise CatalogError("manifest counts values must be integers")
    return manifest


def validate_catalog(catalog: dict) -> None:
    if not isinstance(catalog, dict) or catalog.get("schema") != SCHEMA:
        raise CatalogError("catalog schema must be %d" % SCHEMA)

    source = catalog.get("source")
    if not isinstance(source, dict):
        raise CatalogError("catalog.source must be an object")
    if not re.fullmatch(r"[0-9a-f]{40}", str(source.get("commit", ""))):
        raise CatalogError("source.commit must be a 40-char git sha")
    for key in ("repository", "license", "snapshot_date", "upstream_version"):
        if not source.get(key):
            raise CatalogError("source.%s is required" % key)

    gates = catalog.get("gates")
    if not isinstance(gates, list) or not gates:
        raise CatalogError("gates must be a non-empty list")
    gate_ids = set()
    for gate in gates:
        if not isinstance(gate, dict):
            raise CatalogError("gate entries must be objects")
        for key in ("id", "section", "tier", "class", "tell", "fix"):
            if not str(gate.get(key, "")).strip():
                raise CatalogError("gate missing %s: %r" % (key, gate.get("id")))
        if gate["id"] in gate_ids:
            raise CatalogError("duplicate gate id: %s" % gate["id"])
        gate_ids.add(gate["id"])
        if gate["tier"] not in GATE_TIERS:
            raise CatalogError("unknown gate tier %r on %s" % (gate["tier"], gate["id"]))
        if not CLASS_RE.match(gate["class"]):
            raise CatalogError("bad gate class %r on %s" % (gate["class"], gate["id"]))

    finish = catalog.get("finish_checks")
    if not isinstance(finish, list) or len(finish) != 26:
        raise CatalogError("finish_checks must contain 26 entries")
    if [f.get("id") for f in finish] != ["F%d" % i for i in range(1, 27)]:
        raise CatalogError("finish_checks ids must be F1..F26 in order")
    for item in finish:
        if not str(item.get("text", "")).strip():
            raise CatalogError("finish check %s has no text" % item.get("id"))

    axes = catalog.get("critique_axes")
    if not isinstance(axes, list) or len(axes) != 6:
        raise CatalogError("critique_axes must contain 6 entries")
    if [a.get("id") for a in axes] != ["P", "H", "E", "S", "R", "V"]:
        raise CatalogError("critique_axes ids must be P,H,E,S,R,V in order")
    if [a.get("name") for a in axes] != AXIS_NAMES:
        raise CatalogError("critique_axes names must be %s" % AXIS_NAMES)
    for axis in axes:
        if not axis.get("score3") or not axis.get("score5"):
            raise CatalogError("critique axis %s needs score3 and score5 anchors" % axis.get("id"))

    genres = catalog.get("genres")
    if not isinstance(genres, list) or [g.get("slug") for g in genres] != sorted(GENRE_SLUGS):
        raise CatalogError("genres must be the four known genre slugs")
    for genre in genres:
        if len(str(genre.get("text", ""))) < 100:
            raise CatalogError("genre %s has no usable text" % genre.get("slug"))

    themes = catalog.get("themes")
    if not isinstance(themes, list) or len(themes) != 50:
        raise CatalogError("themes must contain 50 entries")
    theme_slugs = set()
    for theme in themes:
        slug = str(theme.get("slug", ""))
        if not THEME_SLUG_RE.match(slug) or slug in theme_slugs:
            raise CatalogError("bad or duplicate theme slug: %r" % slug)
        theme_slugs.add(slug)
        if theme.get("genre") not in GENRE_SLUGS:
            raise CatalogError("theme %s has unknown genre %r" % (slug, theme.get("genre")))
        for key in ("name", "posture", "material", "tokens_css", "do_nots", "build_hint"):
            if not str(theme.get(key, "")).strip():
                raise CatalogError("theme %s missing %s" % (slug, key))
        if ":root" not in theme["tokens_css"] or "--color-" not in theme["tokens_css"]:
            raise CatalogError("theme %s tokens_css lacks :root or --color-*" % slug)
        keywords = theme.get("keywords")
        if not isinstance(keywords, list) or len(keywords) < 5:
            raise CatalogError("theme %s needs at least five keywords" % slug)
        if not all(isinstance(k, str) and k.strip() for k in keywords):
            raise CatalogError("theme %s has an empty keyword" % slug)

    jobs = catalog.get("jobs")
    if not isinstance(jobs, list) or [j.get("slug") for j in jobs] != list(JOB_SLUGS):
        raise CatalogError("jobs must be the ten known slugs in order")
    for job in jobs:
        for key in ("title", "action", "sections", "ends", "text"):
            if len(str(job.get(key, "")).strip()) < 10:
                raise CatalogError("job %s missing %s" % (job.get("slug"), key))

    macros = catalog.get("macrostructures")
    if not isinstance(macros, list) or len(macros) != 21:
        raise CatalogError("macrostructures must contain 21 entries")
    macro_slugs = [m.get("slug") for m in macros]
    if len(set(macro_slugs)) != 21 or macro_slugs != sorted(macro_slugs):
        raise CatalogError("macrostructure slugs must be unique and sorted")
    for macro in macros:
        if len(str(macro.get("text", ""))) < 80:
            raise CatalogError("macrostructure %s has too little text" % macro.get("slug"))

    photos = catalog.get("photos")
    if not isinstance(photos, dict):
        raise CatalogError("photos summary missing")
    if photos.get("total") != 755 or photos.get("actual") != 755:
        raise CatalogError("photos total/actual must both be 755")
    licenses = photos.get("licenses")
    if not isinstance(licenses, dict) or not licenses:
        raise CatalogError("photo license counts must be an object")
    if not all(isinstance(k, str) and type(v) is int and v > 0 for k, v in licenses.items()):
        raise CatalogError("photo license counts must be positive integers")
    if sum(licenses.values()) != 755:
        raise CatalogError("photo license counts must sum to 755")


def load_catalog(root: Path = ROOT, verify: bool = True) -> dict:
    root = Path(root)
    catalog_path = root / "data" / "catalog.json"
    manifest = load_manifest(root)
    try:
        raw = catalog_path.read_bytes()
    except OSError as exc:
        raise CatalogError("cannot read %s: %s" % (catalog_path, exc)) from exc
    if verify:
        digest = sha256_bytes(raw)
        if digest != manifest["catalog_sha256"]:
            raise CatalogError("catalog sha256 mismatch: expected %s got %s" % (manifest["catalog_sha256"], digest))
        if len(raw) != manifest["catalog_bytes"]:
            raise CatalogError("catalog size mismatch: expected %s got %d" % (manifest["catalog_bytes"], len(raw)))
    try:
        catalog = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogError("catalog is not valid UTF-8 JSON: %s" % exc) from exc
    validate_catalog(catalog)
    if verify:
        counts = manifest["counts"]
        gates = catalog["gates"]
        expected = {
            "gates": len(gates),
            "floor": sum(g["tier"] == "Floor" for g in gates),
            "reflex": sum(g["tier"] == "Reflex" for g in gates),
            "ledger": sum(g["tier"] == "Ledger" for g in gates),
            "finish_checks": len(catalog["finish_checks"]),
            "critique_axes": len(catalog["critique_axes"]),
            "themes": len(catalog["themes"]),
            "jobs": len(catalog["jobs"]),
            "genres": len(catalog["genres"]),
            "macrostructures": len(catalog["macrostructures"]),
            "photos": catalog["photos"]["total"],
        }
        for key, actual in expected.items():
            if counts.get(key) != actual:
                raise CatalogError("manifest count %s=%r does not match catalog %d" % (key, counts.get(key), actual))
        if catalog["source"]["commit"] != manifest["upstream_commit"]:
            raise CatalogError("manifest upstream_commit differs from catalog source.commit")
    return catalog


CJK_CONCEPTS = (
    ("医疗", "health healthcare clinic medical patient"),
    ("健康", "health healthcare wellness"),
    ("诊所", "clinic healthcare doctor"),
    ("医院", "hospital healthcare clinic"),
    ("患者", "patient healthcare"),
    ("预约", "book booking appointment schedule"),
    ("预订", "book booking reservation"),
    ("订位", "book booking reservation table"),
    ("餐厅", "restaurant food menu booking"),
    ("咖啡", "coffee cafe"),
    ("商店", "shop store buy ecommerce product"),
    ("购买", "buy shop store purchase checkout"),
    ("电商", "ecommerce shop store buy product"),
    ("商品", "product shop store buy"),
    ("订阅", "subscribe newsletter mailing list"),
    ("邮件", "newsletter email subscribe"),
    ("简报", "newsletter subscribe issue"),
    ("通讯", "newsletter subscribe dispatch"),
    ("活动", "event attend conference festival"),
    ("会议", "conference attend event summit"),
    ("大会", "conference attend event summit"),
    ("门票", "ticket attend event booking"),
    ("报名", "register attend sign up event"),
    ("招聘", "hire careers jobs staffing"),
    ("求职", "hire careers jobs"),
    ("职位", "hire careers jobs"),
    ("加入", "join membership community"),
    ("社群", "community join membership club"),
    ("会员", "membership join member club"),
    ("俱乐部", "club join membership"),
    ("播客", "podcast listen episode"),
    ("试听", "listen podcast music album"),
    ("音乐", "music listen album playlist stream"),
    ("专辑", "album listen music"),
    ("下载", "try download install app"),
    ("应用", "app try download install"),
    ("试用", "try free trial demo"),
    ("体验", "try demo experience app"),
    ("访问", "visit hours address location museum"),
    ("博物馆", "museum gallery visit exhibition"),
    ("展览", "exhibition gallery museum visit"),
    ("画廊", "gallery exhibition visit art"),
    ("开放时间", "visit hours opening times"),
    ("地址", "visit location address hours"),
    ("旅行", "travel visit destination guide"),
    ("开发者", "developer api sdk cli docs"),
    ("接口", "api developer sdk docs"),
    ("文档", "docs documentation api developer"),
    ("开源", "open source developer github"),
    ("基础设施", "infrastructure developer platform backend"),
    ("数据", "data analytics dataset figures"),
    ("设计", "design studio portfolio agency"),
    ("作品集", "portfolio design studio photography"),
    ("工作室", "studio agency creative design"),
    ("摄影", "photography portfolio photo"),
    ("时尚", "fashion editorial atelier"),
    ("香水", "fragrance atelier perfume"),
    ("农场", "farm agriculture field records"),
    ("教育", "education school course learning"),
    ("课程", "course education learning workshop"),
    ("学校", "school education learning"),
    ("健身", "fitness gym wellness training"),
    ("睡眠", "sleep wellness app calm"),
    ("财务", "finance banking accounting"),
    ("银行", "bank finance accounting"),
    ("游戏", "game indie gaming studio"),
    ("创意", "creative studio agency"),
    ("婚礼", "wedding event celebration"),
    ("出版", "publishing editorial book magazine"),
    ("杂志", "magazine editorial publishing"),
    ("博客", "blog writing editorial newsletter"),
    ("写作", "writing editorial newsletter"),
    ("旅行团", "travel visit tour"),
)


def expand_brief(brief: str) -> str:
    base = normalize(brief)
    extras = []
    raw = brief or ""
    for cjk, english in CJK_CONCEPTS:
        if cjk in raw:
            extras.append(english)
    if extras:
        return base + " " + normalize(" ".join(extras))
    return base


JOB_KEYWORDS = {
    "subscribe": ["subscribe", "subscription", "newsletter", "email digest", "waitlist", "mailing list",
                  "dispatch", "latest issue", "订阅", "邮件", "简报", "通讯", "候补", "周刊"],
    "book": ["book", "booking", "reserve", "reservation", "appointment", "schedule", "table", "room",
             "预约", "预订", "订位", "挂号", "订房"],
    "visit": ["visit", "opening hours", "hours", "location", "address", "museum", "gallery", "attraction",
              "plan your visit", "访问", "开放时间", "地址", "博物馆", "画廊", "展览"],
    "attend": ["attend", "conference", "event", "summit", "festival", "tickets", "meetup", "register",
               "活动", "会议", "大会", "门票", "报名", "音乐节"],
    "buy": ["buy", "shop", "store", "product", "cart", "checkout", "purchase", "ecommerce", "merchandise",
            "购买", "商店", "电商", "商品", "下单"],
    "try": ["try", "download", "install", "app", "free trial", "get the app", "demo", "launch",
            "试用", "下载", "应用", "体验"],
    "sign-up": ["sign up", "signup", "create account", "register", "start free", "free account",
                "注册", "开户", "创建账号", "开始使用"],
    "hire": ["hire", "hiring", "careers", "jobs", "join our team", "recruiter", "staffing",
             "招聘", "求职", "职位", "加入我们"],
    "join": ["join", "membership", "member", "community", "club", "become a member",
             "加入", "会员", "社群", "俱乐部"],
    "listen": ["listen", "podcast", "episode", "album", "playlist", "music", "stream",
               "播客", "试听", "音乐", "专辑", "节目"],
}


def infer_job(brief: str, catalog: dict, explicit: Optional[str] = None) -> dict:
    jobs = {j["slug"]: j for j in catalog["jobs"]}
    if explicit is not None:
        if explicit not in jobs:
            raise CatalogError("unknown job %r; choose one of: %s" % (explicit, ", ".join(JOB_SLUGS)))
        return {"job": jobs[explicit], "inferred": False, "score": None, "matched": []}
    if not isinstance(brief, str) or not brief.strip():
        raise CatalogError("brief must be non-empty")
    hay = expand_brief(brief)
    scored = []
    for slug in JOB_SLUGS:
        matched = []
        score = 0
        for phrase in JOB_KEYWORDS[slug]:
            if phrase_in(hay, phrase):
                matched.append(phrase)
                words = len(normalize(phrase).split())
                score += 2 if words > 1 else 1
        scored.append((score, slug, matched))
    best_score = max(item[0] for item in scored)
    if best_score == 0:
        raise CatalogError("cannot infer a job from the brief; pass --job with one of: %s" % ", ".join(JOB_SLUGS))
    winners = [item for item in scored if item[0] == best_score]
    if len(winners) > 1:
        tied = ", ".join(item[1] for item in winners)
        raise CatalogError("brief is ambiguous between jobs (%s); pass --job explicitly" % tied)
    score, slug, matched = winners[0]
    return {"job": jobs[slug], "inferred": True, "score": score, "matched": matched}


def match_keywords(brief: str, keywords: list) -> tuple:
    hay = expand_brief(brief)
    matched = []
    score = 0
    for keyword in keywords:
        if phrase_in(hay, keyword):
            matched.append(keyword)
            words = len(normalize(keyword).split())
            score += 2 if words > 1 else 1
    return score, matched


def _tie_key(seed: str, slug: str) -> str:
    return hashlib.sha256((normalize(seed) + "|" + slug).encode("utf-8")).hexdigest()


def score_themes(brief: str, catalog: dict, genre: Optional[str] = None, exclude=None,
                 limit: int = 3, seed: str = "0") -> dict:
    if not isinstance(brief, str) or not brief.strip():
        raise CatalogError("brief must be non-empty")
    if not isinstance(limit, int) or limit < 1 or limit > 50:
        raise CatalogError("limit must be an integer between 1 and 50")
    if genre is not None and genre not in GENRE_SLUGS:
        raise CatalogError("unknown genre %r; choose one of: %s" % (genre, ", ".join(GENRE_SLUGS)))
    themes = catalog["themes"]
    known = {t["slug"] for t in themes}
    excluded = []
    for slug in exclude or []:
        if slug not in known:
            raise CatalogError("unknown theme in --exclude: %s" % slug)
        if slug not in excluded:
            excluded.append(slug)
    candidates = [t for t in themes if t["slug"] not in excluded and (genre is None or t["genre"] == genre)]
    if not candidates:
        raise CatalogError("no themes remain after genre/exclude filters")
    rows = []
    for theme in candidates:
        score, matched = match_keywords(brief, theme["keywords"])
        rows.append((theme, score, matched))
    any_match = any(score > 0 for _, score, _ in rows)
    if any_match:
        rows.sort(key=lambda row: (-row[1], _tie_key(seed, row[0]["slug"]), row[0]["slug"]))
    else:
        rows.sort(key=lambda row: (_tie_key(seed, row[0]["slug"]), row[0]["slug"]))
    picks = []
    for index, (theme, score, matched) in enumerate(rows[:limit], start=1):
        picks.append({"rank": index, "score": score, "matched_keywords": list(matched), "theme": theme})
    return {
        "genre_filter": genre,
        "excluded": excluded,
        "seed": seed,
        "mode": "matched" if any_match else "dealt_by_seed",
        "picks": picks,
    }


def get_theme(catalog: dict, slug: str) -> dict:
    for theme in catalog["themes"]:
        if theme["slug"] == slug:
            return theme
    raise CatalogError("unknown theme slug: %s" % slug)


def gate_index(catalog: dict) -> dict:
    return {gate["id"]: gate for gate in catalog["gates"]}


def stats(catalog: dict) -> dict:
    gates = catalog["gates"]
    return {
        "gates": len(gates),
        "floor": sum(g["tier"] == "Floor" for g in gates),
        "reflex": sum(g["tier"] == "Reflex" for g in gates),
        "ledger": sum(g["tier"] == "Ledger" for g in gates),
        "finish_checks": len(catalog["finish_checks"]),
        "critique_axes": len(catalog["critique_axes"]),
        "themes": len(catalog["themes"]),
        "jobs": len(catalog["jobs"]),
        "genres": len(catalog["genres"]),
        "macrostructures": len(catalog["macrostructures"]),
        "photos": catalog["photos"]["total"],
    }


def _reconfigure_stdout():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


def main(argv=None) -> int:
    _reconfigure_stdout()
    parser = argparse.ArgumentParser(description="Verify or query the anti-slop design gate catalog.")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("verify", help="verify manifest hash, counts and catalog shape")
    stats_parser = sub.add_parser("stats", help="print catalog counts")
    stats_parser.add_argument("--json", action="store_true")
    deal_parser = sub.add_parser("deal", help="score and deal themes for a brief")
    deal_parser.add_argument("brief")
    deal_parser.add_argument("--genre", choices=GENRE_SLUGS)
    deal_parser.add_argument("--seed", default="0")
    deal_parser.add_argument("--limit", type=int, default=3)
    deal_parser.add_argument("--exclude", default="")
    deal_parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        catalog = load_catalog(ROOT)
    except CatalogError as exc:
        print("CATALOG ERROR: %s" % exc, file=sys.stderr)
        return 2
    if args.command == "stats":
        data = stats(catalog)
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
        else:
            print(" ".join("%s=%s" % (k, v) for k, v in data.items()))
        return 0
    if args.command == "deal":
        try:
            result = score_themes(args.brief, catalog, genre=args.genre, seed=args.seed,
                                  limit=args.limit, exclude=[s.strip() for s in args.exclude.split(",") if s.strip()])
        except CatalogError as exc:
            print("PLAN ERROR: %s" % exc, file=sys.stderr)
            return 2
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print("mode=%s seed=%s" % (result["mode"], result["seed"]))
            for pick in result["picks"]:
                theme = pick["theme"]
                print("%d. %s (%s, %s) score=%d matched=%s" % (
                    pick["rank"], theme["name"], theme["slug"], theme["genre"], pick["score"],
                    ", ".join(pick["matched_keywords"]) or "-"))
        return 0
    if args.command in (None, "verify"):
        data = stats(catalog)
        manifest = load_manifest(ROOT)
        file_count = sum(1 for item in ROOT.rglob("*")
                         if item.is_file() and "__pycache__" not in item.parts and item.suffix != ".pyc")
        print("CATALOG OK: sha256=%s files=%d gates=%d floor=%d reflex=%d ledger=%d themes=%d jobs=%d macros=%d photos=%d" % (
            manifest["catalog_sha256"][:12], file_count, data["gates"], data["floor"],
            data["reflex"], data["ledger"], data["themes"], data["jobs"], data["macrostructures"], data["photos"]))
        return 0
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
