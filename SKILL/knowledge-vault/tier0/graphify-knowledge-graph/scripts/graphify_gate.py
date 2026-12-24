import argparse
import fnmatch
import json
import os
import re
import stat
from pathlib import Path
import sys

DEFAULT_EXCLUDES = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", "graphify-out", "graphify-build-failure.json", ".idea", ".vscode", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".next", ".cache", "target", "coverage", ".parcel-cache", ".turbo"}
SECRET_NAMES = {".env", ".env.local", ".env.production", ".npmrc", ".netrc", ".pgpass", "id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", ".git-credentials", "credentials", "credentials.json", "credentials.yml", "credentials.yaml", "auth.json", "service-account.json", "application_default_credentials.json", "secrets.json", "secrets.yaml", "secrets.yml", "terraform.tfstate", "terraform.tfstate.backup", "cert.p8"}
SECRET_SUFFIXES = {".gpg", ".asc", ".pem", ".p12", ".pfx", ".key", ".p8", ".tfvars", ".kdbx", ".ovpn", ".jks", ".keystore", ".ppk"}
CONFIDENCE_FIELDS = ("confidence", "confidence_tag", "confidenceTag", "evidence_tag")
CONFIDENCE_VALUES = {"EXTRACTED", "INFERRED", "AMBIGUOUS"}
SOURCE_FIELDS = ("source", "sources", "file", "path", "source_file", "sourceFile")


def read_ignore(root):
    path = root / ".graphifyignore"
    if not path.exists():
        return []
    patterns = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        value = raw.strip()
        if not value or value.startswith("#"):
            continue
        if value.startswith("!"):
            raise ValueError("scope audit does not support negated .graphifyignore rules")
        normalized = value.replace(chr(92), "/")
        if normalized.startswith("./"):
            normalized = normalized[2:]
        patterns.append(normalized.rstrip("/"))
    return patterns


def matches_ignore(relative, patterns):
    value = relative.replace(os.sep, "/").strip("/")
    parts = value.split("/") if value else []
    for pattern in patterns:
        if fnmatch.fnmatch(value, pattern) or fnmatch.fnmatch(value, pattern + "/*"):
            return True
        if pattern in parts:
            return True
    return False


def is_secret(path):
    name = path.name.lower()
    return name == ".env" or name.startswith(".env") or name.startswith("id_rsa") or name.startswith("id_ed25519") or name.startswith("id_ecdsa") or name.startswith("id_dsa") or name in SECRET_NAMES or path.suffix.lower() in SECRET_SUFFIXES


HAS_PATH_JUNCTION = hasattr(Path, "is_junction")
REPARSE_POINT_FLAG = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)


def _reparse_fallback(path):
    if os.name != "nt":
        return False
    try:
        attributes = os.lstat(path).st_file_attributes
    except (AttributeError, OSError):
        return False
    if not attributes & REPARSE_POINT_FLAG:
        return False
    try:
        os.readlink(path)
        return True
    except OSError:
        pass
    try:
        return path.is_dir()
    except OSError:
        return True


def is_link_like(path):
    if path.is_symlink():
        return True
    if HAS_PATH_JUNCTION:
        return bool(path.is_junction())
    return _reparse_fallback(path)

def scope_audit(root_value, output_value='graphify-out', max_files=5000, allow_symlinks=False, files_out=None):
    problems = []
    stats = {'files': 0, 'skipped_directories': 0, 'skipped_files': 0, 'symlinks': 0}
    root = Path(root_value).expanduser().resolve()
    if not root.is_dir():
        return ['input directory does not exist: ' + str(root)], stats
    home = Path.home().resolve()
    system = Path(os.environ.get('SystemRoot', '/etc')).resolve()
    if root == Path(root.anchor) or root == home or root in home.parents or root == system or root in system.parents or system in root.parents:
        return ['refuse broad root; choose a project subdirectory: ' + str(root)], stats
    output = Path(output_value)
    output = output.resolve() if output.is_absolute() else (root / output).resolve()
    if output == root:
        return ['output directory must not equal input root'], stats
    try:
        patterns = read_ignore(root)
    except (OSError, UnicodeError, ValueError) as exc:
        return [str(exc)], stats
    output_relative = None
    try:
        output_relative = output.relative_to(root).as_posix()
    except ValueError:
        pass
    def onerror(exc):
        problems.append("cannot inspect directory: " + str(exc))
    for current, directories, files in os.walk(root, followlinks=False, onerror=onerror):
        current_path = Path(current)
        kept = []
        for name in directories:
            candidate = current_path / name
            relative = candidate.relative_to(root).as_posix()
            if is_link_like(candidate):
                stats['symlinks'] += 1
                if not allow_symlinks:
                    problems.append('symlink was not audited: ' + relative)
            elif name in DEFAULT_EXCLUDES or matches_ignore(relative, patterns) or (output_relative and (relative == output_relative or relative.startswith(output_relative + '/'))):
                stats['skipped_directories'] += 1
            else:
                kept.append(name)
        directories[:] = kept
        for name in files:
            candidate = current_path / name
            relative = candidate.relative_to(root).as_posix()
            if is_link_like(candidate):
                stats['symlinks'] += 1
                if not allow_symlinks:
                    problems.append('symlink was not audited: ' + relative)
                continue
            if name in DEFAULT_EXCLUDES or matches_ignore(relative, patterns) or (output_relative and relative.startswith(output_relative + '/')):
                stats['skipped_files'] += 1
                continue
            if is_secret(candidate):
                problems.append('secret-like file is not excluded: ' + relative)
                continue
            stats['files'] += 1
            if files_out is not None:
                files_out.append(relative)
            if stats['files'] > max_files:
                problems.append('file budget exceeded: more than ' + str(max_files) + ' files')
                return problems, stats
    stats['root'] = str(root)
    stats['output'] = str(output)
    stats['ignore_rules'] = len(patterns)
    return problems, stats


def usable_id(value):
    if isinstance(value, str):
        return value if value else None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def edge_endpoint(value):
    if isinstance(value, dict):
        value = value.get('id')
    return usable_id(value)


def source_problem(node, source_root, fields=SOURCE_FIELDS, require_location=False):
    value = next((node.get(field) for field in fields if node.get(field)), None)
    if value is None:
        return 'no source pointer'
    if not isinstance(value, str):
        return 'source pointer is not a string'
    if source_root is None:
        return None
    root = Path(source_root).expanduser().resolve()
    path = Path(value)
    candidate = (path if path.is_absolute() else root / path).resolve()
    if candidate != root and root not in candidate.parents:
        return 'source pointer escapes input root: ' + value
    if not candidate.is_file():
        return 'source file does not exist: ' + value
    location = node.get('source_location')
    if location is None:
        if require_location or (node.get('_callable') and node.get('_origin') == 'ast'):
            return 'source_location is required'
        return None
    if not isinstance(location, str):
        return 'source_location is not a string'
    match = re.fullmatch(r'L(\d+)(?:-L?(\d+))?', location)
    if not match:
        return 'source_location is not L<n>: ' + str(location)
    start = int(match.group(1))
    end = int(match.group(2) or start)
    lines = candidate.read_text(encoding='utf-8', errors='replace').splitlines()
    if start < 1 or end < start or end > len(lines):
        return 'source_location is outside file: ' + location
    if node.get('_callable') and node.get('_origin') == 'ast':
        label = str(node.get('label', '')).rstrip('()').split('.')[-1]
        if label and not any(label in line for line in lines[max(0, start - 2):min(len(lines), end + 1)]):
            return 'callable label is not near source_location: ' + label
    return None

def verify_outputs(out_value, source_root=None):
    out = Path(out_value).expanduser().resolve()
    problems = []
    stats = {'output': str(out), 'nodes': 0, 'edges': 0, 'source_backed_nodes': 0, 'source_validated': source_root is not None, 'confidence': {}}
    for name in ('graph.html', 'GRAPH_REPORT.md', 'graph.json'):
        path = out / name
        try:
            exists = path.is_file() and path.stat().st_size > 0
        except OSError:
            exists = False
        if not exists:
            problems.append('missing or empty output: ' + name)
    graph_path = out / 'graph.json'
    if problems:
        return problems, stats
    try:
        data = json.loads(graph_path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return ['graph.json is not readable JSON: ' + str(exc)], stats
    if not isinstance(data, dict):
        return ['graph.json root must be an object'], stats
    graph_meta = data.get('graph')
    schema = graph_meta.get('schema_version') if isinstance(graph_meta, dict) else None
    if not isinstance(schema, int) or isinstance(schema, bool) or schema < 1:
        problems.append('graph.graph.schema_version must be a positive integer')
    nodes = data.get('nodes')
    edges = data.get('links', data.get('edges'))
    if not isinstance(nodes, list) or not nodes:
        problems.append('graph.nodes must be a non-empty array')
        nodes = nodes if isinstance(nodes, list) else []
    if not isinstance(edges, list) or not edges:
        problems.append('graph links/edges must be a non-empty array')
        edges = edges if isinstance(edges, list) else []
    ids = set()
    for index, node in enumerate(nodes):
        if not isinstance(node, dict):
            problems.append('node ' + str(index) + ' is not an object')
            continue
        node_id = usable_id(node.get('id'))
        if node_id is None:
            problems.append('node ' + str(index) + ' has no usable id')
            continue
        node_key = str(node_id)
        if node_key in ids:
            problems.append('duplicate node id: ' + str(node_id))
        ids.add(node_key)
        source_error = source_problem(node, source_root)
        if source_error is None:
            stats['source_backed_nodes'] += 1
        elif source_error != 'no source pointer':
            problems.append('node ' + str(node_id) + ': ' + source_error)
    for index, edge in enumerate(edges):
        if not isinstance(edge, dict):
            problems.append('edge ' + str(index) + ' is not an object')
            continue
        source = edge_endpoint(edge.get('source'))
        target = edge_endpoint(edge.get('target'))
        if source is None or target is None or str(source) not in ids or str(target) not in ids:
            problems.append('edge ' + str(index) + ' has an unknown endpoint')
        raw_confidence = next((edge.get(field) for field in CONFIDENCE_FIELDS if edge.get(field) is not None), None)
        if raw_confidence is None:
            problems.append('edge ' + str(index) + ' has no confidence tag')
            continue
        confidence = str(raw_confidence).upper()
        if confidence not in CONFIDENCE_VALUES:
            problems.append('edge ' + str(index) + ' has unknown confidence: ' + str(raw_confidence))
            continue
        edge_source_error = source_problem(edge, source_root, fields=("source_file", "sourceFile", "file"), require_location=(confidence == "EXTRACTED"))
        if confidence == 'EXTRACTED' and edge_source_error:
            problems.append('edge ' + str(index) + ': ' + edge_source_error)
        elif confidence != 'EXTRACTED' and edge_source_error not in (None, 'no source pointer'):
            problems.append('edge ' + str(index) + ': ' + edge_source_error)
        stats['confidence'][confidence] = stats['confidence'].get(confidence, 0) + 1
    stats['nodes'] = len(nodes)
    stats['edges'] = len(edges)
    if stats['confidence'].get('AMBIGUOUS'):
        stats['review_required'] = 'AMBIGUOUS edges require source review before relying on them'
    if nodes and stats['source_backed_nodes'] == 0:
        problems.append('no node carries a validated source pointer')
    html = (out / 'graph.html').read_text(encoding='utf-8', errors='replace').lower()
    if '<html' not in html and '<!doctype html' not in html:
        problems.append('graph.html does not look like an HTML document')
    return problems, stats


def main(argv=None):
    parser = argparse.ArgumentParser(description='Scope and output gates for Graphify')
    sub = parser.add_subparsers(dest='command', required=True)
    scope = sub.add_parser('scope')
    scope.add_argument('root')
    scope.add_argument('--output', default='graphify-out')
    scope.add_argument('--max-files', type=int, default=5000)
    scope.add_argument('--allow-symlinks', action='store_true')
    verify = sub.add_parser('verify')
    verify.add_argument('output')
    verify.add_argument('--source-root')
    verify.add_argument('--structural-only', action='store_true')
    args = parser.parse_args(argv)
    if args.command == 'verify' and not args.source_root and not args.structural_only:
        parser.error('verify requires --source-root; use --structural-only only for a non-provenance check')
    if args.command == 'scope':
        problems, stats = scope_audit(args.root, args.output, args.max_files, args.allow_symlinks)
    else:
        problems, stats = verify_outputs(args.output, args.source_root)
    print(json.dumps({'ok': not problems, 'stats': stats, 'problems': problems}, ensure_ascii=False, indent=2))
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())