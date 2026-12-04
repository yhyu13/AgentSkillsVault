import argparse
import hashlib
import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from compare import compare, fingerprint


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def build():
    tasks = ('brand-intro', 'clip-sync', 'tutorial-recut')
    plan = {
        'version': 1,
        'conditions_sha256': sha('synthetic conditions; not a production record'),
        'baseline_plugins': {'frame-inspector': '1.0.0'},
        'candidate_plugins': {'frame-inspector': '1.0.0', 'cue-probe': '1.0.0'},
        'limits': {'min_tasks': 3, 'min_token_saving_bp': 1000, 'max_trial_token_increase_bp': 500,
                   'max_task_token_increase_bp': 300, 'min_quality': 70, 'max_mean_quality_drop': 0,
                   'max_task_mean_quality_drop': 1, 'max_trial_quality_drop': 2},
        'trials': [{'id': f'{task}-1', 'task': task, 'input_sha256': sha(task)} for task in tasks],
    }
    digest = fingerprint(plan)

    def make_run(label, tokens, scores):
        return {'plan_sha256': digest, 'conditions_sha256': plan['conditions_sha256'],
                'plugins': dict(plan[f'{label}_plugins']),
                'trials': [{'id': row['id'], 'input_sha256': row['input_sha256'], 'status': 'ok',
                            'tokens': tokens[index], 'quality': scores[index], 'critical_pass': True,
                            'evidence': f'synthetic:{label}:{row["id"]}'}
                           for index, row in enumerate(plan['trials'])]}

    return plan, make_run('baseline', (12000, 18000, 10000), (86, 90, 80)), make_run('candidate', (11200, 12400, 8400), (87, 89, 83))


def main():
    parser = argparse.ArgumentParser(description='Run synthetic example; no production metrics.')
    parser.add_argument('--out', type=Path, help='Optional new directory for the three input files.')
    args = parser.parse_args()
    plan, baseline, candidate = build()
    if args.out:
        args.out.mkdir()
        for name, value in [('plan', plan), ('baseline', baseline), ('candidate', candidate)]:
            (args.out / f'{name}.json').write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    result = compare(plan, baseline, candidate, baseline['plan_sha256'])
    print(json.dumps({'synthetic': True, **result}, indent=2))
    return 0 if result['verdict'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main())
