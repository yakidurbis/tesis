"""Automatic remediation engine.

Maps failing controls from a scan to Ansible roles and executes them
to bring the system back into a compliant state.
"""

import logging
from typing import Any, Dict, List, Optional

from .ansible_runner import run_playbook

DEFAULT_PLAYBOOK = 'playbooks/remediate.yml'


def _group_failing_controls(results: List[Dict],
                            policy: Dict) -> Dict[str, List[str]]:
    """Group failing control IDs by remediation role.

    Returns a dict mapping role name -> list of control IDs.
    """
    controls_map = {}
    for c in policy.get('controls', []):
        controls_map[c['id']] = c

    groups: Dict[str, List[str]] = {}
    for r in results:
        if r.get('status') != 'fail':
            continue
        cid = r.get('id')
        control = controls_map.get(cid)
        if not control:
            continue
        remediation = control.get('remediation')
        if not remediation:
            continue
        role = remediation.get('role')
        if not role:
            continue
        groups.setdefault(role, []).append(cid)

    return groups


def remediate(results: List[Dict],
              policy: Dict,
              playbook: str = DEFAULT_PLAYBOOK,
              inventory: Optional[str] = None,
              dry_run: bool = False,
              logger: Optional[logging.Logger] = None) -> Dict[str, Any]:
    """Run remediation for all failing controls.

    Args:
        results: Scan results from ScannerEngine.run()
        policy: Loaded policy dict.
        playbook: Path to the Ansible playbook.
        inventory: Optional Ansible inventory path.
        dry_run: If True, only log what would be done.
        logger: Optional logger.

    Returns:
        Dict with keys: total, remediated, failed, skipped, details.
    """
    logger = logger or logging.getLogger('scm_remediation')
    groups = _group_failing_controls(results, policy)

    if not groups:
        logger.info('No failing controls with remediation defined')
        return {
            'total': 0,
            'remediated': 0,
            'failed': 0,
            'skipped': 0,
            'details': [],
        }

    details: List[Dict] = []
    total_controls = sum(len(ids) for ids in groups.values())

    for role, control_ids in sorted(groups.items()):
        logger.info('Remediating role %s (%d controls)',
                     role, len(control_ids), extra={
                         'role': role, 'count': len(control_ids),
                         'control_ids': control_ids,
                     })

        if dry_run:
            details.append({
                'role': role,
                'control_ids': control_ids,
                'status': 'dry_run',
                'returncode': None,
            })
            continue

        result = run_playbook(
            playbook_path=playbook,
            inventory=inventory,
            extra_vars={'target_role': role},
            tags=['remediate'],
        )

        status = 'success' if result['success'] else 'failed'
        details.append({
            'role': role,
            'control_ids': control_ids,
            'status': status,
            'returncode': result['returncode'],
            'stdout': result['stdout'],
            'stderr': result['stderr'],
        })

        if result['success']:
            logger.info('Role %s applied successfully', role,
                         extra={'role': role, 'returncode': result['returncode']})
        else:
            logger.error('Role %s failed (rc=%d)', role, result['returncode'],
                          extra={'role': role, 'returncode': result['returncode']})

    remediated = sum(1 for d in details if d['status'] == 'success')
    failed = sum(1 for d in details if d['status'] == 'failed')
    skipped = sum(1 for d in details if d['status'] == 'dry_run')

    return {
        'total': total_controls,
        'remediated': remediated,
        'failed': failed,
        'skipped': skipped,
        'details': details,
    }
