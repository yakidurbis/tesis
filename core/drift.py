"""Drift detection module.

Compares consecutive scan results to detect configuration drift —
changes from a compliant to a non-compliant state (or vice versa).
"""

import json
import logging
from typing import Dict, Any, List, Optional

from sqlalchemy import create_engine
from sqlalchemy.sql import select

from controller.db import (
    drift_events,
    scan_results,
    insert_event,
    query_scan_results,
    get_latest_run_ids,
    DB_PATH,
)


def _build_diff(old: dict, new: dict) -> str:
    """Build a human-readable diff string between two result dicts."""
    old_detail = old.get('detail', old)
    new_detail = new.get('detail', new)

    if isinstance(old_detail, dict) and isinstance(new_detail, dict):
        changes = []
        all_keys = set(old_detail.keys()) | set(new_detail.keys())
        for k in sorted(all_keys):
            if k in ('control_id', 'file', 'compliant'):
                continue
            ov = old_detail.get(k)
            nv = new_detail.get(k)
            if ov != nv:
                changes.append(f'{k}: {ov} -> {nv}')
        if changes:
            return '; '.join(changes)

    old_status = old.get('status')
    new_status = new.get('status')
    return f'status: {old_status} -> {new_status}'


def _severity_for(status: str, previous_status: str) -> str:
    """Determine severity based on direction of change."""
    if status == 'fail' and previous_status == 'pass':
        return 'high'
    if status == 'pass' and previous_status == 'fail':
        return 'info'
    if status == 'error':
        return 'high'
    return 'medium'


def compare_runs(previous_results: List[Dict], current_results: List[Dict]) -> List[Dict]:
    """Compare two scan runs and return drift events.

    Each drift event has: control_id, old_status, new_status, diff, severity.
    """
    prev_map: Dict[str, Dict] = {}
    for r in previous_results:
        prev_map[r.get('id')] = r

    current_map: Dict[str, Dict] = {}
    for r in current_results:
        current_map[r.get('id')] = r

    events: List[Dict] = []
    all_ids = set(prev_map.keys()) | set(current_map.keys())

    for cid in sorted(all_ids):
        prev = prev_map.get(cid)
        curr = current_map.get(cid)

        if prev and curr:
            old_status = prev.get('status')
            new_status = curr.get('status')
            if old_status == new_status:
                continue
            events.append({
                'control_id': cid,
                'description': curr.get('description', prev.get('description')),
                'old_status': old_status,
                'new_status': new_status,
                'diff': _build_diff(prev, curr),
                'severity': _severity_for(new_status, old_status),
            })
        elif curr:
            events.append({
                'control_id': cid,
                'description': curr.get('description'),
                'old_status': None,
                'new_status': curr.get('status'),
                'diff': 'new control',
                'severity': 'info',
            })

    return events


def detect_drift(node: str, current_results: List[Dict],
                 db_path: str = DB_PATH,
                 logger: Optional[logging.Logger] = None) -> int:
    """Detect drift by comparing the latest scan with current results.

    Returns the number of drift events detected (and persisted).
    """
    logger = logger or logging.getLogger('scm_drift')
    engine = create_engine(db_path)

    run_ids = get_latest_run_ids(engine, node=node, limit=2)
    if len(run_ids) < 2:
        logger.info('Need at least 2 scans to detect drift',
                     extra={'found': len(run_ids), 'node': node})
        return 0

    previous_results = query_scan_results(engine, run_id=run_ids[1], node=node)

    if not previous_results:
        logger.info('No previous scan results for node', extra={'node': node})
        return 0

    normalized_prev = []
    for r in previous_results:
        normalized_prev.append({
            'id': r.get('control_id'),
            'description': r.get('description'),
            'status': r.get('status'),
            'detail': json.loads(r.get('detail_json')) if r.get('detail_json') else {},
        })

    drift_events_list = compare_runs(normalized_prev, current_results)
    current_run_id = current_results[0].get('run_id') if current_results else None

    for ev in drift_events_list:
        diff_text = ev['diff']
        if isinstance(diff_text, dict):
            diff_text = json.dumps(diff_text, ensure_ascii=False)

        insert_event(
            engine,
            node=node,
            control_id=ev['control_id'],
            severity=ev['severity'],
            diff=diff_text,
            run_id=current_run_id,
        )
        logger.warning('Drift event', extra={
            'control_id': ev['control_id'],
            'old_status': ev['old_status'],
            'new_status': ev['new_status'],
            'severity': ev['severity'],
        })

    return len(drift_events_list)
