"""Compliance metrics computation for CIS benchmarks.

Provides score calculation, category breakdown, and trend analysis.
"""

import json
import logging
from typing import Any, Dict, List, Optional

from sqlalchemy import create_engine

from controller.db import (
    query_scan_results,
    get_latest_run_ids,
    DB_PATH,
)

CATEGORY_LABELS = {
    'file_parameter': 'SSH Hardening',
    'file_permission': 'File Permissions',
    'kernel_parameter': 'Kernel Parameters',
    'service_status': 'System Services',
    'file_content': 'File Content',
}


def _category_for(r: Dict) -> str:
    return r.get('type') or r.get('control_type', 'unknown')


def compute_metrics(results: List[Dict], policy: Optional[Dict] = None) -> Dict:
    """Compute compliance metrics from a list of scan results."""
    total = len(results)
    passed = sum(1 for r in results if r.get('status') == 'pass')
    failed = sum(1 for r in results if r.get('status') == 'fail')
    errored = sum(1 for r in results if r.get('status') == 'error')
    evaluable = passed + failed
    score = round((passed / evaluable * 100), 1) if evaluable > 0 else 0.0

    categories: Dict[str, Dict] = {}
    for r in results:
        cat = _category_for(r)
        if cat not in categories:
            categories[cat] = {'pass': 0, 'fail': 0, 'error': 0}
        status = r.get('status', 'error')
        if status in categories[cat]:
            categories[cat][status] += 1

    category_breakdown = []
    for cat_key, counts in sorted(categories.items()):
        cat_total = counts['pass'] + counts['fail']
        cat_score = round((counts['pass'] / cat_total * 100), 1) if cat_total > 0 else 0.0
        category_breakdown.append({
            'category': cat_key,
            'label': CATEGORY_LABELS.get(cat_key, cat_key),
            'passed': counts['pass'],
            'failed': counts['fail'],
            'errored': counts['error'],
            'total': cat_total + counts['error'],
            'score': cat_score,
        })

    return {
        'score': score,
        'total': total,
        'passed': passed,
        'failed': failed,
        'errored': errored,
        'evaluable': evaluable,
        'categories': category_breakdown,
    }


def compute_trend(engine, node: str, current_run_id: str,
                  current_metrics: Dict) -> Optional[Dict]:
    """Compare current metrics against the previous run."""
    run_ids = get_latest_run_ids(engine, node=node, limit=2)
    previous_run_id = None
    for rid in run_ids:
        if rid != current_run_id:
            previous_run_id = rid
            break

    if not previous_run_id:
        return None

    prev_results = query_scan_results(engine, run_id=previous_run_id, node=node)
    if not prev_results:
        return None

    normalized = []
    for r in prev_results:
        normalized.append({
            'id': r.get('control_id'),
            'type': r.get('control_type'),
            'status': r.get('status'),
        })

    prev_metrics = compute_metrics(normalized)
    score_change = round(current_metrics['score'] - prev_metrics['score'], 1)

    return {
        'previous_run_id': previous_run_id,
        'previous_score': prev_metrics['score'],
        'score_change': score_change,
        'direction': 'up' if score_change > 0 else ('down' if score_change < 0 else 'stable'),
    }
