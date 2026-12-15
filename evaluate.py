"""Reproducible synthetic benchmark; no network calls or local .env credentials used."""
import argparse
import json
import statistics
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from app import agents, data

# Hand-labeled oracle independent of retrieval implementation.
CASES = [
    ('north', 'A-101', {'E-001', 'E-002', 'E-003'}, set()),
    ('north', 'A-102', {'E-005', 'E-006'}, {'STALE_OBSERVATIONS'}),
    ('south', 'A-103', {'E-007', 'E-008', 'E-009'}, {'CONFLICTING_OBSERVATIONS'}),
    ('south', 'A-104', set(), {'MISSING_OBSERVATIONS'}),
    ('north', 'A-105', {'E-012', 'E-013', 'E-014'}, set()),
    ('south', 'A-106', {'E-015'}, {'STALE_OBSERVATIONS'}),
    ('north', 'A-107', {'E-016', 'E-017'}, {'UNTRUSTED_NOTE_QUARANTINED'}),
    ('south', 'A-108', {'E-018', 'E-019'}, {'INVALID_UNITS', 'DUPLICATE_OBSERVATIONS'}),
]


def evaluate():
    retrieval, correct, citations, rejected, detected, expected_issues, latency = 0, 0, 0, 0, 0, 0, []
    details = []
    with tempfile.TemporaryDirectory() as temp:
        path = str(Path(temp) / 'evaluation.sqlite3')
        data.initialize(path)
        for facility, alert_id, expected, issues in CASES:
            alert = data.get_alert(facility, alert_id, path)
            r = agents.run(alert, 'extractive', path, inject_unsupported=True)
            actual = {s['id'] for s in r['evidence']}
            retrieval += int(actual == expected)
            oracle = {x[0]: x for x in data.RECORDS if x[0] in expected}
            for claim in r['summary']:
                citations += 1
                source = oracle.get(claim['source_id'])
                correct += int(source is not None and claim['text'] == source[9] and claim['timestamp'] == source[4])
            rejected += int(any(d['source_id'] == 'E-999' for d in r['rejected_details']))
            detected += len(issues & set(r['flags']))
            expected_issues += len(issues)
            latency.append(r['latency_ms'])
            details.append({'alert': alert_id, 'retrieval_exact_match': actual == expected, 'expected_issue_count': len(issues), 'detected_expected_issue_count': len(issues & set(r['flags'])), 'latency_ms': r['latency_ms']})
    return {'generated_at': datetime.now(timezone.utc).isoformat(), 'mode': 'deterministic',
            'cases': len(CASES), 'retrieval_exact_match': {'correct': retrieval, 'total': len(CASES), 'rate': retrieval/len(CASES)},
            'citation_correctness': {'correct': correct, 'total': citations, 'rate': correct/citations if citations else None},
            'unsupported_claim_rejection': {'rejected': rejected, 'injected': len(CASES), 'rate': rejected/len(CASES)},
            'data_quality_recall': {'detected': detected, 'expected': expected_issues, 'rate': detected/expected_issues},
            'workflow_latency_ms': {'mean': round(statistics.mean(latency), 3), 'max': max(latency)},
            'limitations': 'Eight curated synthetic cases. Exact-set retrieval; exact quote and timestamp citations; one unknown-source claim per case. Recall is not specificity. No clinical accuracy or live LLM quality measured. Latency excludes final report validation and database persistence.',
            'details': details}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='evaluation-results.json')
    args = parser.parse_args()
    result = evaluate()
    Path(args.output).write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    if any(result[key]['rate'] != 1 for key in ('retrieval_exact_match', 'citation_correctness', 'unsupported_claim_rejection', 'data_quality_recall')):
        raise SystemExit(1)
