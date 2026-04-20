import json
import logging
from pathlib import Path
from typing import List, Dict, Any

import jsonschema

from .checks import FileParameterCheck


class ConfigLoader:
    """Carga una política JSON desde archivo y la valida mínimamente.

    En producción se debe usar `jsonschema` para validación completa.
    """

    @staticmethod
    def load(path: str) -> Dict[str, Any]:
        p = Path(path)
        with p.open('r', encoding='utf-8') as f:
            policy = json.load(f)

        # Validate policy against schema if available
        schema_path = Path(p.parent.parent / 'config' / 'policy_schema.json')
        if schema_path.exists():
            schema = json.loads(schema_path.read_text(encoding='utf-8'))
            jsonschema.validate(instance=policy, schema=schema)
        return policy


class ScannerEngine:
    """Motor principal: ejecuta controles definidos en la política y
    devuelve resultados estructurados.

    Diseño orientado a extensibilidad: cada control se mapea a una clase
    de `checks` que implementa `run()` para evaluar la configuración.
    """

    def __init__(self, policy_path: str, logger: logging.Logger = None):
        self.policy = ConfigLoader.load(policy_path)
        self.logger = logger or logging.getLogger('scm_scanner')

    def run(self) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        controls = self.policy.get('controls', [])
        for c in controls:
            try:
                check = self._map_control_to_check(c)
                res = check.run()
                results.append({
                    'id': c.get('id'),
                    'description': c.get('description'),
                    'status': 'pass' if res['compliant'] else 'fail',
                    'detail': res,
                })
            except Exception as e:
                self.logger.exception('Error running control %s', c.get('id'))
                results.append({
                    'id': c.get('id'),
                    'description': c.get('description'),
                    'status': 'error',
                    'detail': str(e),
                })
        return results

    def _map_control_to_check(self, control: Dict[str, Any]):
        """Factory simple: por el momento mapea controles tipo archivo/parametro
        a `FileParameterCheck`. Expandible para otros tipos.
        """
        # Future: support control types in policy
        return FileParameterCheck(
            file_path=control.get('file_path'),
            parameter=control.get('parameter'),
            expected_value=control.get('expected_value'),
            control_id=control.get('id'),
        )
