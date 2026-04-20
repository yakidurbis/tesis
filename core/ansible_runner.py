"""Pequeño wrapper para invocar playbooks de remediación.

En producción preferir `ansible-runner` o API de Ansible en lugar de subprocess.
Aquí usamos `subprocess` de forma controlada para mantener dependencia mínima.
"""
import subprocess
from typing import List


def run_playbook(playbook_path: str, inventory: str = None, extra_vars: dict = None) -> int:
    cmd: List[str] = ['ansible-playbook', playbook_path]
    if inventory:
        cmd += ['-i', inventory]
    if extra_vars:
        # pasar como JSON para evitar shell injection
        import json
        cmd += ['--extra-vars', json.dumps(extra_vars, ensure_ascii=False)]
    proc = subprocess.run(cmd, check=False)
    return proc.returncode
