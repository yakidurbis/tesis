"""CLI to run the audit engine locally.

Usage:
    python -m core.scanner --policy config/cis_v1.json
    python -m core.scanner --policy config/cis_v1.json --db --node server01
    python -m core.scanner --policy config/cis_v1.json --remediate
    python -m core.scanner --policy config/cis_v1.json --db --watch --interval 3600
"""
import argparse
import json
import platform
import sys
import time
from pathlib import Path

from .engine import ScannerEngine
from .drift import detect_drift
from .log import setup_logging
from .metrics import compute_metrics, compute_trend
from .remediation import remediate
from .reporting import generate_html_report
from controller.db import init_db, insert_scan_result, generate_run_id


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='SCM Security scanner')
    parser.add_argument('--policy', '-p', required=True,
                        help='Path to policy JSON file')
    parser.add_argument('--output', '-o',
                        help='JSON file to write results')
    parser.add_argument('--db', action='store_true',
                        help='Persist results to database')
    parser.add_argument('--db-path', default='sqlite:///db/drift.db',
                        help='Database connection string')
    parser.add_argument('--node', default=platform.node(),
                        help='Node name for DB persistence')
    parser.add_argument('--verbose', '-v', action='store_true',
                        help='Enable debug logging')
    parser.add_argument('--drift', action='store_true',
                        help='Enable drift detection (requires --db)')
    parser.add_argument('--remediate', action='store_true',
                        help='Auto-remediate failing controls via Ansible')
    parser.add_argument('--remediate-playbook',
                        default='playbooks/remediate.yml',
                        help='Ansible playbook for remediation')
    parser.add_argument('--remediate-inventory',
                        help='Ansible inventory file')
    parser.add_argument('--dry-run', action='store_true',
                        help='Show what remediation would do without running')
    parser.add_argument('--watch', action='store_true',
                        help='Run continuously in watch mode')
    parser.add_argument('--interval', type=int, default=3600,
                        help='Seconds between scans in watch mode (default: 3600)')
    parser.add_argument('--report',
                        help='Generate HTML compliance report (path to output file)')
    return parser.parse_args(argv)


def run_scan(args, logger, db_engine=None):
    """Execute a single scan cycle. Returns the raw results."""
    engine = ScannerEngine(policy_path=args.policy, logger=logger)
    raw_results = engine.run()

    run_id = generate_run_id() if (args.db or args.drift) else None
    policy_version = engine.policy.get('version')

    output_results = {'run_id': run_id, 'results': raw_results}
    out = json.dumps(output_results, indent=2, ensure_ascii=False)

    if args.output:
        Path(args.output).write_text(out, encoding='utf-8')
        logger.info('Results written to file', extra={
            'path': args.output, 'run_id': run_id,
        })
    else:
        print(out)

    if args.db or args.drift:
        if db_engine is None:
            db_engine = init_db(args.db_path)
        for r in raw_results:
            insert_scan_result(
                engine=db_engine,
                node=args.node,
                control_id=r.get('id'),
                control_type=r.get('type'),
                description=r.get('description'),
                status=r.get('status'),
                detail_json=json.dumps(r.get('detail'), ensure_ascii=False),
                run_id=run_id,
                policy_version=policy_version,
            )
        logger.info('Persisted scan results to DB', extra={
            'count': len(raw_results), 'run_id': run_id, 'node': args.node,
        })

    if args.drift:
        count = detect_drift(
            node=args.node,
            current_results=raw_results,
            db_path=args.db_path,
            logger=logger,
        )
        if count > 0:
            logger.warning('Drift events detected', extra={
                'count': count, 'run_id': run_id,
            })
        else:
            logger.info('No drift detected', extra={'run_id': run_id})

    if args.remediate or args.dry_run:
        remediation_result = remediate(
            results=raw_results,
            policy=engine.policy,
            playbook=args.remediate_playbook,
            inventory=args.remediate_inventory,
            dry_run=args.dry_run,
            logger=logger,
        )
        if not args.dry_run:
            logger.info('Remediation complete', extra={
                'total': remediation_result['total'],
                'remediated': remediation_result['remediated'],
                'failed': remediation_result['failed'],
            })

    if args.report:
        metrics = compute_metrics(raw_results)
        trend = None
        if run_id and (args.db or args.drift):
            trend = compute_trend(db_engine or init_db(args.db_path),
                                  args.node, run_id, metrics)
        path = generate_html_report(
            scan_results=raw_results,
            output_path=args.report,
            policy_name=engine.policy.get('policy_name', 'Unknown'),
            policy_version=policy_version or '',
            run_id=run_id,
            node=args.node,
            trend=trend,
        )
        logger.info('HTML report generated', extra={'path': path})

    return raw_results


def main():
    args = parse_args()
    logger = setup_logging('scm_scanner', verbose=args.verbose)

    if args.watch:
        logger.info('Watch mode started', extra={
            'interval': args.interval, 'node': args.node,
        })
        db_engine = init_db(args.db_path) if (args.db or args.drift) else None
        while True:
            run_scan(args, logger, db_engine)
            logger.info('Sleeping for %d seconds until next scan',
                         args.interval, extra={'interval': args.interval})
            time.sleep(args.interval)
    else:
        run_scan(args, logger)


if __name__ == '__main__':
    main()
