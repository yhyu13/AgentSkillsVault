import copy
import json
from fractions import Fraction

from demo import build
from compare import compare


def observation(audio, video):
    if audio is None or video is None or audio['render_id'] != video['render_id']:
        return {'state': 'unavailable', 'critical_pass': False}
    expected_ms = audio['origin_ms'] + Fraction(audio['sample'] * 1000, audio['hz'])
    actual_ms = video['origin_ms'] + Fraction(video['frame'] * 1000, video['fps'])
    offset_ms = actual_ms - expected_ms
    uncertainty_ms = Fraction(1000, video['fps']) + audio['onset_uncertainty_ms'] + audio['mapping_uncertainty_ms']
    passed = abs(offset_ms) + uncertainty_ms <= video['tolerance_ms']
    return {'state': 'observed', 'offset_ms': float(offset_ms), 'uncertainty_ms': float(uncertainty_ms),
            'critical_pass': passed}


def exercise():
    plan, baseline, candidate = build()
    trial = next(row for row in candidate['trials'] if row['id'] == 'clip-sync-1')
    audio = {'render_id': 'fictional-cut-04', 'origin_ms': 12200, 'sample': 9600, 'hz': 48000,
             'onset_uncertainty_ms': 6, 'mapping_uncertainty_ms': 8}
    video = {'render_id': 'fictional-cut-04', 'origin_ms': 0, 'frame': 629, 'fps': 50, 'tolerance_ms': 250}
    measured = observation(audio, video)
    trial.update(tokens=sum([4800, 5200, 2400]), quality=89,
                 critical_pass=measured['critical_pass'], evidence='synthetic:bundle:clip-sync')
    unavailable = observation(None, video)
    partial = copy.deepcopy(candidate)
    next(row for row in partial['trials'] if row['id'] == trial['id'])['critical_pass'] = unavailable['critical_pass']
    digest = baseline['plan_sha256']
    pass_result = compare(plan, baseline, candidate, digest)
    hold_result = compare(plan, baseline, partial, digest)
    return {'synthetic': True, 'measured': measured, 'with_evidence': pass_result,
            'unavailable': unavailable, 'without_evidence': hold_result}


if __name__ == '__main__':
    output = exercise()
    print(json.dumps(output, indent=2))
    raise SystemExit(0 if (output['with_evidence']['verdict'], output['without_evidence']['verdict']) == ('PASS', 'HOLD') else 1)
