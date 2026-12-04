import argparse
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path


MAX_BYTES = 2_000_000
MAX_TRIALS = 500
BASIS = 10_000
NAME = re.compile(r'[a-z0-9][a-z0-9-]{0,63}')
SHA256 = re.compile(r'[0-9a-f]{64}')
VERSION = re.compile(r'[A-Za-z0-9][A-Za-z0-9+_.:@/-]{0,127}')
STATUSES = {'ok', 'failed', 'timeout'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fields(value, expected, label):
    require(type(value) is dict, f'{label} must be an object')
    require(set(value) == set(expected.split()), f'{label} has missing or unexpected keys; expected {expected}')


def matches(value, pattern, label):
    require(type(value) is str and pattern.fullmatch(value) is not None, f'{label} has an invalid format')


def integer(value, low, high, label):
    require(type(value) is int and low <= value <= high, f'{label} must be an integer from {low} to {high}')


def rows(value, label):
    require(type(value) is list and 1 <= len(value) <= MAX_TRIALS, f'{label} must have 1..{MAX_TRIALS} rows')
    return value


def plugin_map(value, label):
    require(type(value) is dict and len(value) <= 256, f'{label} must be an object with at most 256 plugins')
    for name, version in value.items():
        matches(name, NAME, label + ' plugin ID')
        matches(version, VERSION, label + ' plugin version')


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f'duplicate JSON key: {key!r}')
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f'non-JSON number: {value}')


def load(path):
    with Path(path).open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    return decode(raw)


def decode(raw):
    require(len(raw) <= MAX_BYTES, f'input exceeds {MAX_BYTES} bytes')
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=no_duplicate_keys, parse_constant=reject_constant)


def read_input(path, label):
    try:
        return load(path)
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError(f'{label} file {Path(path).name!r}: {error}') from error


def plan_index(plan):
    fields(plan, 'version conditions_sha256 baseline_plugins candidate_plugins limits trials', 'plan')
    integer(plan['version'], 1, 1, 'plan version')
    matches(plan['conditions_sha256'], SHA256, 'conditions digest')
    before, after = plan['baseline_plugins'], plan['candidate_plugins']
    plugin_map(before, 'baseline')
    plugin_map(after, 'candidate')
    changed = [key for key in before.keys() | after.keys() if before.get(key) != after.get(key)]
    require(len(changed) == 1, 'the plan must change exactly one plugin entry')

    limits = plan['limits']
    fields(limits, 'min_tasks min_token_saving_bp max_trial_token_increase_bp max_task_token_increase_bp min_quality max_mean_quality_drop max_task_mean_quality_drop max_trial_quality_drop', 'limits')
    integer(limits['min_tasks'], 3, MAX_TRIALS, 'minimum tasks')
    integer(limits['min_token_saving_bp'], 1, BASIS - 1, 'minimum token saving (bp)')
    integer(limits['max_trial_token_increase_bp'], 0, BASIS, 'maximum trial token increase (bp)')
    integer(limits['max_task_token_increase_bp'], 0, limits['max_trial_token_increase_bp'], 'maximum task token increase (bp)')
    integer(limits['min_quality'], 1, 100, 'minimum successful quality')
    integer(limits['max_mean_quality_drop'], 0, 100, 'maximum mean quality drop')
    integer(limits['max_trial_quality_drop'], 0, 100, 'maximum trial quality drop')
    integer(limits['max_task_mean_quality_drop'], 0, limits['max_trial_quality_drop'], 'maximum task mean quality drop')
    require(limits['max_mean_quality_drop'] <= limits['max_trial_quality_drop'], 'mean quality limit exceeds single-trial limit')

    trials, task_by_digest = {}, {}
    for row in rows(plan['trials'], 'planned trials'):
        fields(row, 'id task input_sha256', 'planned trial')
        matches(row['id'], NAME, 'trial ID')
        matches(row['task'], NAME, 'task ID')
        matches(row['input_sha256'], SHA256, 'input digest')
        require(row['id'] not in trials, f'duplicate planned trial: {row["id"]}')
        first_task = task_by_digest.setdefault(row['input_sha256'], row['task'])
        require(first_task == row['task'], 'different tasks cannot share the same input digest')
        trials[row['id']] = row
    counts = Counter(row['task'] for row in trials.values())
    require(len(counts) >= limits['min_tasks'], 'too few distinct planned tasks')
    require(len(set(counts.values())) == 1, 'the plan must balance the number of trials per task')
    return changed[0], trials


def canonical_digest(plan):
    canonical = json.dumps(plan, sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    return hashlib.sha256(canonical.encode('ascii')).hexdigest()


def fingerprint(plan):
    plan_index(plan)
    return canonical_digest(plan)


def run_index(run, label, plan, digest, trials):
    fields(run, 'plan_sha256 conditions_sha256 plugins trials', label)
    require(run['plan_sha256'] == digest, f'{label} plan digest mismatch')
    require(run['conditions_sha256'] == plan['conditions_sha256'], f'{label} conditions digest mismatch')
    require(run['plugins'] == plan[f'{label}_plugins'], f'{label} plugin map mismatch')
    indexed = {}
    for row in rows(run['trials'], f'{label} trials'):
        fields(row, 'id input_sha256 status tokens quality critical_pass evidence', f'{label} trial')
        trial_id = row['id']
        matches(trial_id, NAME, f'{label} trial ID')
        require(trial_id in trials and trial_id not in indexed, f'{label} unexpected or duplicate trial: {trial_id}')
        require(row['input_sha256'] == trials[trial_id]['input_sha256'], f'{label} input digest mismatch: {trial_id}')
        status = row['status']
        require(type(status) is str and status in STATUSES, f'{label} invalid status: {trial_id}')
        integer(row['tokens'], int(status == 'ok'), 10**12, f'{label} tokens: {trial_id}')
        integer(row['quality'], 0, 100, f'{label} quality: {trial_id}')
        require(type(row['critical_pass']) is bool, f'{label} critical_pass must be boolean: {trial_id}')
        require(status == 'ok' or (row['quality'] == 0 and not row['critical_pass']), f'{label} failed trial must have quality 0 and critical_pass false: {trial_id}')
        evidence = row['evidence']
        require(type(evidence) is str and bool(evidence.strip()) and len(evidence) <= 512 and not any(unicodedata.category(char) in {'Cc', 'Zl', 'Zp', 'Cs'} for char in evidence), f'{label} needs a single-line evidence reference: {trial_id}')
        indexed[trial_id] = row
    missing = sorted(trials.keys() - indexed.keys())
    require(not missing, f'{label} missing planned trials: {", ".join(missing)}')
    return indexed


def compare(plan, baseline, candidate, expected_plan):
    changed, trials = plan_index(plan)
    matches(expected_plan, SHA256, 'recorded plan digest')
    digest = canonical_digest(plan)
    require(digest == expected_plan, 'recorded plan digest mismatch; use the pre-run ledger')
    before = run_index(baseline, 'baseline', plan, digest, trials)
    after = run_index(candidate, 'candidate', plan, digest, trials)
    limits = plan['limits']
    blockers = []
    for label, run in [('baseline', before), ('candidate', after)]:
        for trial_id in trials:
            row = run[trial_id]
            if row['status'] != 'ok' or not row['critical_pass'] or row['quality'] < limits['min_quality']:
                blockers.append({'run': label, 'trial': trial_id, 'status': row['status'],
                                 'critical_pass': row['critical_pass'], 'quality': row['quality'], 'evidence': row['evidence']})
    summary = {'plan_sha256': digest, 'changed_plugin': changed, 'paired_trials': len(trials),
               'distinct_tasks': len({row['task'] for row in trials.values()})}
    if blockers:
        return dict(summary, verdict='HOLD', blockers=blockers,
                    reasons=['failed, timed-out, failed a critical check, or quality is below the floor'])

    pairs, reasons = [], []
    tasks = defaultdict(list)
    total_before = total_after = quality_delta = 0
    for trial_id, row in trials.items():
        first, second = before[trial_id], after[trial_id]
        token_delta = second['tokens'] - first['tokens']
        score_delta = second['quality'] - first['quality']
        total_before += first['tokens']
        total_after += second['tokens']
        quality_delta += score_delta
        if token_delta * BASIS > first['tokens'] * limits['max_trial_token_increase_bp']:
            reasons.append(f'{trial_id}: token increase exceeds trial limit')
        if -score_delta > limits['max_trial_quality_drop']:
            reasons.append(f'{trial_id}: quality drop exceeds trial limit')
        pair = {'id': trial_id, 'task': row['task'], 'baseline_tokens': first['tokens'],
                'candidate_tokens': second['tokens'], 'quality_delta': score_delta,
                'baseline_evidence': first['evidence'], 'candidate_evidence': second['evidence']}
        pairs.append(pair)
        tasks[row['task']].append(pair)

    task_summaries = []
    for task, group in sorted(tasks.items()):
        size = len(group)
        group_before = sum(pair['baseline_tokens'] for pair in group)
        group_after = sum(pair['candidate_tokens'] for pair in group)
        group_quality = sum(pair['quality_delta'] for pair in group)
        task_summaries.append({'task': task, 'pairs': size, 'baseline_tokens': group_before,
                               'candidate_tokens': group_after, 'mean_quality_delta': round(group_quality / size, 3)})
        if (group_after - group_before) * BASIS > group_before * limits['max_task_token_increase_bp']:
            reasons.append(f'{task}: token increase exceeds task limit')
        if -group_quality > size * limits['max_task_mean_quality_drop']:
            reasons.append(f'{task}: mean quality drop exceeds task limit')
    saved = total_before - total_after
    if saved * BASIS < total_before * limits['min_token_saving_bp']:
        reasons.append('aggregate token saving below minimum')
    if -quality_delta > len(pairs) * limits['max_mean_quality_drop']:
        reasons.append('mean quality drop exceeds limit')
    return dict(summary, verdict='HOLD' if reasons else 'PASS', reasons=reasons, pairs=pairs,
                task_summaries=task_summaries,
                baseline_tokens=total_before, candidate_tokens=total_after,
                token_saving_bp=round(saved * BASIS / total_before, 2),
                mean_quality_delta=round(quality_delta / len(pairs), 3))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Validate a paired single-plugin harness experiment.')
    sub = parser.add_subparsers(dest='command', required=True)
    printer = sub.add_parser('fingerprint', help='Validate and hash a frozen plan.')
    printer.add_argument('plan')
    checker = sub.add_parser('compare', help='Check two complete result sets against the frozen plan.')
    checker.add_argument('plan')
    checker.add_argument('baseline')
    checker.add_argument('candidate')
    checker.add_argument('--expect-plan', required=True, help='Plan SHA-256 from the independent pre-run record.')
    args = parser.parse_args(argv)
    try:
        plan = read_input(args.plan, 'plan')
        if args.command == 'fingerprint':
            print(fingerprint(plan))
            return 0
        result = compare(plan, read_input(args.baseline, 'baseline'), read_input(args.candidate, 'candidate'), args.expect_plan)
        print(json.dumps(result, indent=2))
        return 0 if result['verdict'] == 'PASS' else 1
    except (OSError, ValueError, RecursionError) as error:
        print(json.dumps({'verdict': 'INVALID', 'error': str(error)}), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
