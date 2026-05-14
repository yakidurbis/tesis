import json
import logging
from pathlib import Path
from typing import Dict, Any, List

import jsonschema

from .checks import (
    FileParameterCheck,
    FileContentCheck,
    ServiceStatusCheck,
    FilePermissionCheck,
    KernelParameterCheck,
)


CHECK_REGISTRY = {
    'file_parameter': FileParameterCheck,
    'file_content': FileContentCheck,
    'service_status': ServiceStatusCheck,
    'file_permission': FilePermissionCheck,
    'kernel_parameter': KernelParameterCheck,
}


class ConfigLoader:
    """Loads a JSON policy from file and validates it against the schema."""

    @staticmethod
    def load(path: str) -> Dict[str, Any]:
        p = Path(path)
        with p.open('r', encoding='utf-8') as f:
            policy = json.load(f)

        schema_path = Path(p.parent.parent / 'config' / 'policy_schema.json')
        if schema_path.exists():
            schema = json.loads(schema_path.read_text(encoding='utf-8'))
            jsonschema.validate(instance=policy, schema=schema)
        return policy


class ScannerEngine:
    """Core engine: executes controls defined in a policy and returns structured results."""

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
                    'type': c.get('type', 'file_parameter'),
                    'description': c.get('description'),
                    'status': 'pass' if res.get('compliant') else 'fail',
                    'detail': res,
                })
            except Exception as e:
                self.logger.exception('Error running control', extra={
                    'control_id': c.get('id'),
                    'control_type': c.get('type'),
                })
                results.append({
                    'id': c.get('id'),
                    'description': c.get('description'),
                    'status': 'error',
                    'detail': str(e),
                })
        return results

    def _map_control_to_check(self, control: Dict[str, Any]):
        check_type = control.get('type', 'file_parameter')
        if check_type == 'file_parameter':
            return FileParameterCheck(
                file_path=control.get('file_path'),
                parameter=control.get('parameter'),
                expected_value=control.get('expected_value'),
                control_id=control.get('id'),
            )
        elif check_type == 'file_content':
            return FileContentCheck(
                file_path=control.get('file_path'),
                pattern=control.get('pattern'),
                should_match=control.get('should_match', True),
                control_id=control.get('id'),
            )
        elif check_type == 'service_status':
            return ServiceStatusCheck(
                service_name=control.get('service_name'),
                state=control.get('state', 'running'),
                enabled=control.get('enabled', True),
                control_id=control.get('id'),
            )
        elif check_type == 'file_permission':
            return FilePermissionCheck(
                file_path=control.get('file_path'),
                expected_mode=control.get('expected_mode'),
                expected_owner=control.get('expected_owner'),
                expected_group=control.get('expected_group'),
                control_id=control.get('id'),
            )
        elif check_type == 'kernel_parameter':
            return KernelParameterCheck(
                parameter=control.get('parameter'),
                expected_value=control.get('expected_value'),
                control_id=control.get('id'),
            )
        else:
            raise ValueError(f'Unknown check type: {check_type}')
