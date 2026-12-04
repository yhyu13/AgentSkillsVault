import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'examples'))
from demo import build
from compare import compare, decode, fingerprint, main


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.plan, self.before, self.after = build()
        self.expected = self.before['plan_sha256']

    def rebind(self):
        digest = fingerprint(self.plan)
        self.before['plan_sha256'] = self.after['plan_sha256'] = digest
        self.expected = digest

    def check(self):
        return compare(self.plan, self.before, self.after, self.expected)

    def test_happy_path_and_pair_order(self):
        self.after['trials'].reverse()
        result = self.check()
        self.assertEqual(result['verdict'], 'PASS')
        self.assertEqual(result['token_saving_bp'], 2000)
        self.assertEqual(result['changed_plugin'], 'cue-probe')

    def test_version_is_not_boolean(self):
        self.plan['version'] = True
        with self.assertRaisesRegex(ValueError, 'plan version'):
            self.check()

    def test_one_change_only(self):
        for plugins in ({'frame-inspector': '1.0.0'}, {'unrelated': '1.0.0'}):
            with self.subTest(plugins=plugins):
                self.plan['candidate_plugins'] = plugins
                with self.assertRaisesRegex(ValueError, 'exactly one'):
                    self.check()

    def test_removal_or_replacement_is_one_change(self):
        for plugins in ({}, {'frame-inspector': '2.0.0'}):
            with self.subTest(plugins=plugins):
                self.plan['candidate_plugins'] = self.after['plugins'] = plugins
                self.rebind()
                self.assertEqual(self.check()['changed_plugin'], 'frame-inspector')

    def test_balance_and_input_aliases(self):
        second = copy.deepcopy(self.plan['trials'][0])
        second['id'] += '-repeat'
        self.plan['trials'].append(second)
        with self.assertRaisesRegex(ValueError, 'balance'):
            self.check()
        second['task'] += '-alias'
        with self.assertRaisesRegex(ValueError, 'same input digest'):
            self.check()

    def test_plan_drift(self):
        self.plan['limits']['min_token_saving_bp'] += 1
        self.before['plan_sha256'] = self.after['plan_sha256'] = fingerprint(self.plan)
        with self.assertRaisesRegex(ValueError, 'recorded plan digest mismatch'):
            self.check()

    def test_same_conditions_and_input(self):
        self.after['conditions_sha256'] = 'a' * 64
        with self.assertRaisesRegex(ValueError, 'conditions digest mismatch'):
            self.check()
        self.after['conditions_sha256'] = self.plan['conditions_sha256']
        self.after['trials'][0]['input_sha256'] = 'a' * 64
        with self.assertRaisesRegex(ValueError, 'input digest mismatch'):
            self.check()

    def test_actual_plugin_map_is_checked(self):
        self.before['plugins']['other'] = '0.2'
        with self.assertRaisesRegex(ValueError, 'plugin map mismatch'):
            self.check()

    def test_missing_and_duplicate_trial(self):
        self.after['trials'].pop()
        with self.assertRaisesRegex(ValueError, 'missing planned trials'):
            self.check()
        self.after['trials'].append(self.after['trials'][0])
        with self.assertRaisesRegex(ValueError, 'duplicate trial'):
            self.check()

    def test_no_bool_tokens_or_int_booleans(self):
        row = self.after['trials'][0]
        for bad in (True, 0, 10.0, '10'):
            with self.subTest(bad=bad):
                row['tokens'] = bad
                with self.assertRaisesRegex(ValueError, 'tokens'):
                    self.check()
        row.update(tokens=11200, critical_pass=1)
        with self.assertRaisesRegex(ValueError, 'must be boolean'):
            self.check()

    def test_failed_baseline_and_failed_candidate_block(self):
        for run in (self.before, self.after):
            with self.subTest(run=run):
                original = run['trials'][0].copy()
                run['trials'][0].update(status='timeout', tokens=43, quality=0, critical_pass=False)
                result = self.check()
                self.assertEqual(result['verdict'], 'HOLD')
                self.assertNotIn('token_saving_bp', result)
                run['trials'][0] = original

    def test_critical_failure_and_missing_evidence(self):
        self.after['trials'][1]['critical_pass'] = False
        self.assertEqual(self.check()['blockers'][0]['trial'], 'clip-sync-1')
        self.after['trials'][1]['evidence'] = ' '
        with self.assertRaisesRegex(ValueError, 'single-line evidence'):
            self.check()

    def test_unicode_line_break_and_unpaired_surrogate_are_invalid(self):
        for character in ('\u2028', '\u2029', '\u0085', '\ud800'):
            with self.subTest(character=character):
                self.after['trials'][1]['evidence'] = f'one{character}two'
                with self.assertRaisesRegex(ValueError, 'single-line evidence'):
                    self.check()

    def test_absolute_quality_floor_applies_to_both_arms(self):
        for run in (self.before, self.after):
            original = run['trials'][0]['quality']
            run['trials'][0]['quality'] = 69
            self.assertEqual(self.check()['blockers'][0]['quality'], 69)
            run['trials'][0]['quality'] = original

    def test_single_case_regression_not_hidden_by_mean(self):
        self.after['trials'][0]['quality'] -= 4
        self.after['trials'][2]['quality'] += 4
        result = self.check()
        self.assertEqual(result['verdict'], 'HOLD')
        self.assertGreater(result['mean_quality_delta'], 0)
        self.assertIn('brand-intro-1: quality drop exceeds trial limit', result['reasons'])

    def test_mean_guard_when_every_trial_meets_its_guard(self):
        for original, candidate in zip(self.before['trials'], self.after['trials']):
            candidate['quality'] = original['quality'] - 1
        self.assertEqual(self.check()['reasons'], ['mean quality drop exceeds limit'])

    def test_single_case_token_bloat_not_hidden_by_sum(self):
        self.after['trials'][0]['tokens'] = 12601
        self.assertIn('brand-intro-1: token increase exceeds trial limit', self.check()['reasons'])

    def test_group_regressions_do_not_require_a_single_trial_violation(self):
        self.after['trials'][0].update(quality=84, tokens=12480)
        self.after['trials'][1]['quality'] = 92
        for batch in (self.plan, self.before, self.after):
            batch['trials'].extend({**row, 'id': row['id'] + '-repeat'} for row in list(batch['trials']))
        self.after['trials'][3]['tokens'] = 12360
        self.rebind()
        result = self.check()
        self.assertEqual(result['verdict'], 'HOLD')
        self.assertEqual(result['task_summaries'][0], {'task': 'brand-intro', 'pairs': 2,
                                                       'baseline_tokens': 24000, 'candidate_tokens': 24840,
                                                       'mean_quality_delta': -2})
        self.assertEqual(result['reasons'], ['brand-intro: token increase exceeds task limit',
                                            'brand-intro: mean quality drop exceeds task limit'])

    def test_threshold_exact_then_one_token_worse(self):
        for row, tokens in zip(self.after['trials'], (10800, 16200, 9000)):
            row['tokens'] = tokens
        self.assertEqual(self.check()['verdict'], 'PASS')
        self.after['trials'][0]['tokens'] += 1
        self.assertEqual(self.check()['reasons'], ['aggregate token saving below minimum'])

    def test_cli_and_malformed_json(self):
        files = {f'{name}.json': json.dumps(value).encode('utf-8') for name, value in
                 [('plan', self.plan), ('baseline', self.before), ('candidate', self.after)]}
        command = ['compare', *files, '--expect-plan', self.expected]
        with patch('compare.load', side_effect=lambda path: decode(files[path])), contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(main(command), 0)
            self.assertEqual(json.loads(output.getvalue())['verdict'], 'PASS')
            self.after['trials'][0]['critical_pass'] = False
            files['candidate.json'] = json.dumps(self.after).encode('utf-8')
            self.assertEqual(main(command), 1)
            files['candidate.json'] = b'{"x":1,"x":2}'
            self.assertEqual(main(command), 2)
            self.assertIn("candidate file 'candidate.json': duplicate JSON key", json.loads(error.getvalue())['error'])
        with self.assertRaisesRegex(ValueError, 'non-JSON'):
            decode(b'{"version":NaN}')


if __name__ == '__main__':
    unittest.main(verbosity=2)
