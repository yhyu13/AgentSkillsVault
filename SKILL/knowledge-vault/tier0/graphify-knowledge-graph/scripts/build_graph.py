import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from graphify_gate import scope_audit, verify_outputs


def run(command, cwd):
    result = subprocess.run(command, cwd=str(cwd), text=True, encoding='utf-8', errors='replace', capture_output=True)
    print('$ ' + ' '.join(str(item) for item in command))
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError('command failed with exit ' + str(result.returncode))
    return result


def tree_hash(root, files):
    digest = hashlib.sha256()
    for relative in sorted(files):
        path = root / relative
        if path.is_symlink() or not path.is_file():
            continue
        relative_bytes = relative.encode('utf-8')
        content = path.read_bytes()
        digest.update(len(relative_bytes).to_bytes(8, 'big'))
        digest.update(relative_bytes)
        digest.update(len(content).to_bytes(8, 'big'))
        digest.update(content)
    return digest.hexdigest()


def freeze_snapshot(root, files, snapshot):
    for relative in files:
        source = root / relative
        if source.is_symlink() or not source.is_file():
            continue
        target = snapshot / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def write_failure(root, stage, problems, extra=None):
    payload = {'ok': False, 'stage': stage, 'root': str(root), 'problems': problems}
    if extra:
        payload.update(extra)
    handle, temporary = tempfile.mkstemp(prefix='graphify-failure.', suffix='.tmp', dir=root)
    with os.fdopen(handle, 'w', encoding='utf-8') as stream:
        stream.write(json.dumps(payload, ensure_ascii=False, indent=2))
    os.replace(temporary, root / 'graphify-build-failure.json')
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def is_link_like(path):
    if path.is_symlink():
        return True
    checker = getattr(path, 'is_junction', None)
    return bool(checker and checker())


def copy_existing_extras(output, staging):
    if not output.exists() or is_link_like(output):
        return
    base = output.resolve()
    core = {'graph.html', 'GRAPH_REPORT.md', 'graph.json', 'AUDIT_RECEIPT.json'}
    for current, directories, files in os.walk(output, followlinks=False):
        current_path = Path(current)
        directories[:] = [name for name in directories if not is_link_like(current_path / name)]
        for name in files:
            source = current_path / name
            if is_link_like(source) or base not in source.resolve().parents:
                continue
            relative = source.relative_to(output)
            if len(relative.parts) == 1 and name in core:
                continue
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

def publish_atomic(snapshot_output, output, root, receipt):
    if output.exists() and output.resolve() != (root / 'graphify-out'):
        raise OSError('output directory resolves outside the expected path')
    staging = Path(tempfile.mkdtemp(prefix='.graphify-publish-', dir=root.parent))
    backup = None
    published = False
    try:
        copy_existing_extras(output, staging)
        for name in ('graph.html', 'GRAPH_REPORT.md', 'graph.json'):
            shutil.copy2(snapshot_output / name, staging / name)
        (staging / 'AUDIT_RECEIPT.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding='utf-8')
        if output.exists():
            backup = Path(tempfile.mkdtemp(prefix='.graphify-backup-', dir=root.parent))
            backup.rmdir()
            os.replace(output, backup)
        try:
            os.replace(staging, output)
        except OSError as exc:
            if backup is not None and backup.exists() and not output.exists():
                try:
                    os.replace(backup, output)
                    backup = None
                except OSError as restore_error:
                    raise OSError('publish failed and restore failed; backup kept at ' + str(backup) + ': ' + str(restore_error)) from exc
            raise
        published = True
        if backup is not None and backup.exists():
            shutil.rmtree(backup)
            backup = None
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        if published and backup is not None and backup.exists():
            shutil.rmtree(backup, ignore_errors=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Audit, freeze, build and verify a Graphify project')
    parser.add_argument('--root', required=True)
    parser.add_argument('--graphify', default=os.environ.get('GRAPHIFY_BIN') or shutil.which('graphify'))
    parser.add_argument('--code-only', action='store_true')
    parser.add_argument('--allow-semantic', action='store_true')
    parser.add_argument('--backend')
    parser.add_argument('--model')
    parser.add_argument('--token-budget', type=int)
    parser.add_argument('--max-concurrency', type=int)
    parser.add_argument('--max-files', type=int, default=5000)
    args = parser.parse_args(argv)
    semantic = any((args.backend, args.model, args.token_budget, args.max_concurrency))
    if semantic and not args.allow_semantic:
        print('semantic options require --allow-semantic', file=sys.stderr)
        return 2
    if not args.code_only and not args.allow_semantic:
        print('default mode is code-only; full extraction requires --allow-semantic', file=sys.stderr)
        return 2
    if args.allow_semantic and not args.backend:
        print('--allow-semantic requires an explicit --backend', file=sys.stderr)
        return 2
    if args.code_only and semantic:
        print('--code-only cannot be combined with semantic options', file=sys.stderr)
        return 2
    if not args.graphify:
        print('graphify CLI not found; pass --graphify or set GRAPHIFY_BIN', file=sys.stderr)
        return 2
    root = Path(args.root).expanduser().resolve()
    audited_before = []
    problems, scope_stats = scope_audit(root, max_files=args.max_files, files_out=audited_before)
    if problems:
        print(json.dumps({'ok': False, 'stage': 'scope', 'problems': problems, 'stats': scope_stats}, ensure_ascii=False, indent=2))
        return 1
    before_hash = tree_hash(root, audited_before)
    try:
        version = run([args.graphify, '--version'], root).stdout.strip()
    except (RuntimeError, OSError) as exc:
        write_failure(root, 'version', [str(exc)])
        return 1
    extract = [args.graphify, 'extract', None, '--no-cluster']
    if args.code_only:
        extract.append('--code-only')
    for flag, value in (('--backend', args.backend), ('--model', args.model), ('--token-budget', args.token_budget), ('--max-concurrency', args.max_concurrency)):
        if value is not None:
            extract.extend([flag, str(value)])
    with tempfile.TemporaryDirectory(prefix='.graphify-audit-', dir=root.parent) as temporary:
        snapshot = Path(temporary) / 'project'
        snapshot.mkdir()
        freeze_snapshot(root, audited_before, snapshot)
        snapshot_hash = tree_hash(snapshot, audited_before)
        if snapshot_hash != before_hash:
            write_failure(root, 'freeze', ['input tree changed while freezing snapshot'])
            return 1
        extract[2] = str(snapshot)
        try:
            run(extract, snapshot)
            run([args.graphify, 'cluster-only', str(snapshot), '--no-label'], snapshot)
        except (RuntimeError, OSError) as exc:
            write_failure(root, 'build', [str(exc)], {'cli_version': version})
            return 1
        if tree_hash(snapshot, audited_before) != snapshot_hash:
            write_failure(root, 'snapshot', ['snapshot changed during build'])
            return 1
        snapshot_output = snapshot / 'graphify-out'
        problems, output_stats = verify_outputs(snapshot_output, source_root=snapshot)
        if problems:
            write_failure(root, 'verify', problems, {'cli_version': version, 'output_stats': output_stats})
            return 1
        output = root / 'graphify-out'
        audited_after = []
        problems_after, scope_stats_after = scope_audit(root, max_files=args.max_files, files_out=audited_after)
        after_hash = tree_hash(root, audited_after)
        if set(audited_before) != set(audited_after) or before_hash != after_hash:
            problems_after.append('input tree changed during build; publish aborted')
        if problems_after:
            write_failure(root, 'post-audit', problems_after)
            return 1
        receipt = {
            'ok': True,
            'root': str(root),
            'snapshot_frozen': True,
            'root_tree_sha256_before': before_hash,
            'root_tree_sha256_after': after_hash,
            'backend': args.backend,
            'model': args.model,
            'command': extract,
            'original_root': str(root),
            'output': str(output),
            'cli_version': version,
            'semantic': semantic,
            'scope': scope_stats,
            'scope_after': scope_stats_after,
            'output_stats': output_stats,
            'problems': [],
            'finished_at': datetime.datetime.now(datetime.timezone.utc).isoformat()
        }
        try:
            publish_atomic(snapshot_output, output, root, receipt)
        except OSError as exc:
            write_failure(root, 'publish', [str(exc)])
            return 1
        failure_path = root / 'graphify-build-failure.json'
        if failure_path.exists():
            failure_path.unlink()
        print(json.dumps(receipt, ensure_ascii=False, indent=2))
        return 0


if __name__ == '__main__':
    sys.exit(main())
