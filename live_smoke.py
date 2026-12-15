"""Explicit opt-in live provider check using only three synthetic source records."""
import argparse
import json
from app import agents, config, data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live', action='store_true', help='Authorize one live proposal (bounded retries may issue two requests).')
    args = parser.parse_args()
    if not args.live:
        parser.error('Pass --live to authorize a provider request.')
    if not config.llm_config()['key']:
        print(json.dumps({'status': 'skipped', 'reason': 'No configured credentials'}))
        return 2
    alert = dict(zip(('id','facility','patient','label','topic','timestamp'), data.ALERTS[0]))
    records = [dict(zip(('id','facility','patient','category','timestamp','topic','observation_key','value','unit','text'), row)) for row in data.RECORDS if row[0] in ('E-001','E-002','E-003')]
    claims, mode, notice = agents.ClinicalSummaryAgent().propose(records, 'llm')
    verified, rejected, restored = agents.VerificationAgent().inspect(claims, records, alert)
    print(json.dumps({'status': 'passed' if mode == 'llm' and not rejected and claims else 'fallback_or_rejected',
                      'mode': mode, 'notice': notice, 'proposed_claims': len(claims), 'rejected_claims': len(rejected),
                      'retained_records': len(verified), 'restored_records': restored}))
    return 0 if mode == 'llm' and not rejected and claims else 1


if __name__ == '__main__':
    raise SystemExit(main())
