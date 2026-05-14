import os
import re
import stat
import subprocess
from pathlib import Path
from typing import Dict, Any, Optional


class FileParameterCheck:
    """Check key/value parameters in flat config files (e.g., sshd_config)."""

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


class FileContentCheck:
    """Check if a file contains (or not) a given regex pattern."""

    def __init__(self, file_path: str, pattern: str, should_match: bool = True, control_id: str = None):
        self.file_path = file_path
        self.pattern = pattern
        self.should_match = should_match
        self.control_id = control_id

    def run(self) -> Dict[str, Any]:
        p = Path(self.file_path)
        if not p.exists():
            return {
                'control_id': self.control_id,
                'file': self.file_path,
                'compliant': False,
                'error': f'File not found: {self.file_path}',
            }
        content = p.read_text(encoding='utf-8')
        found = re.search(self.pattern, content, re.MULTILINE) is not None
        compliant = found == self.should_match
        return {
            'control_id': self.control_id,
            'file': self.file_path,
            'pattern': self.pattern,
            'should_match': self.should_match,
            'found': found,
            'compliant': compliant,
        }


class ServiceStatusCheck:
    """Check systemd service state and enable status."""

    def __init__(self, service_name: str, state: str = 'running',
                 enabled: bool = True, control_id: str = None):
        self.service_name = service_name
        self.state = state
        self.enabled = enabled
        self.control_id = control_id

    def run(self) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            'control_id': self.control_id,
            'service': self.service_name,
        }

        active = subprocess.run(
            ['systemctl', 'is-active', self.service_name],
            capture_output=True, text=True, check=False
        )
        actual_state = active.stdout.strip()

        enabled_proc = subprocess.run(
            ['systemctl', 'is-enabled', self.service_name],
            capture_output=True, text=True, check=False
        )
        actual_enabled = enabled_proc.stdout.strip()

        state_ok = actual_state == self.state
        enabled_ok = (actual_enabled == 'enabled') == self.enabled

        result['actual_state'] = actual_state
        result['actual_enabled'] = actual_enabled
        result['expected_state'] = self.state
        result['expected_enabled'] = self.enabled
        result['compliant'] = state_ok and enabled_ok
        return result


class FilePermissionCheck:
    """Check file mode, owner and/or group."""

    def __init__(self, file_path: str, expected_mode: str = None,
                 expected_owner: str = None, expected_group: str = None,
                 control_id: str = None):
        self.file_path = file_path
        self.expected_mode = expected_mode
        self.expected_owner = expected_owner
        self.expected_group = expected_group
        self.control_id = control_id

    def run(self) -> Dict[str, Any]:
        import grp
        import pwd

        p = Path(self.file_path)
        if not p.exists():
            return {
                'control_id': self.control_id,
                'file': self.file_path,
                'compliant': False,
                'error': f'File not found: {self.file_path}',
            }

        st = p.stat()
        actual_mode = oct(stat.S_IMODE(st.st_mode))[2:]
        actual_owner = pwd.getpwuid(st.st_uid).pw_name
        actual_group = grp.getgrgid(st.st_gid).gr_name

        compliant = True
        details: Dict[str, Any] = {
            'control_id': self.control_id,
            'file': self.file_path,
        }

        if self.expected_mode:
            details['expected_mode'] = self.expected_mode
            details['actual_mode'] = actual_mode
            if actual_mode != self.expected_mode:
                compliant = False

        if self.expected_owner:
            details['expected_owner'] = self.expected_owner
            details['actual_owner'] = actual_owner
            if actual_owner != self.expected_owner:
                compliant = False

        if self.expected_group:
            details['expected_group'] = self.expected_group
            details['actual_group'] = actual_group
            if actual_group != self.expected_group:
                compliant = False

        details['compliant'] = compliant
        return details


class KernelParameterCheck:
    """Check a sysctl kernel parameter value."""

    def __init__(self, parameter: str, expected_value: str, control_id: str = None):
        self.parameter = parameter
        self.expected_value = expected_value
        self.control_id = control_id

    def run(self) -> Dict[str, Any]:
        result = subprocess.run(
            ['sysctl', '-n', self.parameter],
            capture_output=True, text=True, check=False
        )
        if result.returncode != 0:
            return {
                'control_id': self.control_id,
                'parameter': self.parameter,
                'compliant': False,
                'error': f'Failed to read sysctl: {result.stderr.strip()}',
            }

        actual = result.stdout.strip()
        return {
            'control_id': self.control_id,
            'parameter': self.parameter,
            'expected': self.expected_value,
            'actual': actual,
            'compliant': actual == self.expected_value,
        }
