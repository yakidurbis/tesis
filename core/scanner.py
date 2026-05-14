"""CLI to run the audit engine locally.

Usage:
    python -m core.scanner --policy config/cis_v1.json
    python -m core.scanner --policy config/cis_v1.json --db --node server01
"""
import argparse
import json
import logging
import platform
import sys
from pathlib import Path

from .engine import ScannerEngine
from .drift import detect_drift
from controller.db import init_db, insert_scan_result, generate_run_id


def setup_logging(verbose: bool = False):
    logger = logging.getLogger('scm_scanner')
    handler = logging.StreamHandler(sys.stdout)
    fmt = '%(asctime)s %(levelname)s %(name)s %(message)s'
    handler.setFormatter(logging.Formatter(fmt))
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    return logger


def main():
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
    args = parser.parse_args()

    logger = setup_logging(verbose=args.verbose)

    engine = ScannerEngine(policy_path=args.policy, logger=logger)
    raw_results = engine.run()

    run_id = generate_run_id() if (args.db or args.drift) else None
    policy_version = engine.policy.get('version')

    output_results = {'run_id': run_id, 'results': raw_results}
    out = json.dumps(output_results, indent=2, ensure_ascii=False)

    if args.output:
        Path(args.output).write_text(out, encoding='utf-8')
        logger.info('Results written to %s', args.output)
    else:
        print(out)

    if args.db or args.drift:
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
        logger.info('Persisted %d results to DB (run_id=%s)',
                     len(raw_results), run_id)

    if args.drift:
        if not args.db and not args.db_path:
            logger.warning('--drift requires --db, skipping drift detection')
        else:
            count = detect_drift(
                node=args.node,
                current_results=raw_results,
                db_path=args.db_path,
                logger=logger,
            )
            if count > 0:
                logger.warning('Drift detected: %d event(s)', count)
            else:
                logger.info('No drift detected')


if __name__ == '__main__':
    main()
