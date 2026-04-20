import os
from pathlib import Path
from typing import Dict, Any


class FileParameterCheck:
    """Comprueba parámetros tipo key/value en archivos de configuración planos.

    - `file_path`: ruta al archivo local en el nodo (por ahora, ejecuta localmente)
    - `parameter`: nombre de parámetro a buscar (ej. PermitRootLogin)
    - `expected_value`: valor esperado (ej. "no")

    La clase es idempotente en la evaluación (no modifica nada). La remediación
    debe llevarse a cabo por Ansible/roles separados.
    """

    def __init__(self, file_path: str, parameter: str, expected_value: str, control_id: str = None):
        self.file_path = file_path
        self.parameter = parameter
        self.expected_value = expected_value
        self.control_id = control_id

    def _read_file(self) -> str:
        p = Path(self.file_path)
        if not p.exists():
            raise FileNotFoundError(f'Config file not found: {self.file_path}')
        return p.read_text(encoding='utf-8')

    def _parse_key_value(self, content: str) -> Dict[str, str]:
        """Parsea líneas simples de formato `Key Value` o `Key Value #comment`.

        No sustituye a parsers específicos (sshd_config tiene peculiaridades),
        pero es suficiente para checks declarativos y detección de drift.
        """
        mapping: Dict[str, str] = {}
        for raw in content.splitlines():
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            parts = line.split()
            if len(parts) >= 2:
                key = parts[0]
                value = parts[1]
                mapping[key] = value
        return mapping

    def run(self) -> Dict[str, Any]:
        content = self._read_file()
        kv = self._parse_key_value(content)
        actual = kv.get(self.parameter)
        compliant = (actual == self.expected_value)
        return {
            'control_id': self.control_id,
            'file': self.file_path,
            'parameter': self.parameter,
            'expected': self.expected_value,
            'actual': actual,
            'compliant': compliant,
        }
