"""Wrapper for invoking Ansible playbooks.

In production, prefer `ansible-runner` or the Ansible Python API.
Here we use `subprocess` in a controlled way to keep dependencies minimal.
"""

import json
import subprocess
from typing import Dict, List, Optional


def run_playbook(
    playbook_path: str,
    inventory: Optional[str] = None,
    extra_vars: Optional[dict] = None,
    tags: Optional[List[str]] = None,
) -> Dict:
    """Run an Ansible playbook and return structured results."""
    cmd: List[str] = ['ansible-playbook', playbook_path]

    if inventory:
        cmd += ['-i', inventory]
    if tags:
        cmd += ['--tags', ','.join(tags)]
    if extra_vars:
        cmd += ['--extra-vars', json.dumps(extra_vars, ensure_ascii=False)]

    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)

    return {
        'returncode': proc.returncode,
        'stdout': proc.stdout,
        'stderr': proc.stderr,
        'success': proc.returncode == 0,
    }
