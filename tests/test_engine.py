import json
from pathlib import Path

import pytest
from jsonschema import ValidationError

from core.engine import ConfigLoader, ScannerEngine, CHECK_REGISTRY
from core.checks import (
    FileParameterCheck,
    FileContentCheck,
    ServiceStatusCheck,
    FilePermissionCheck,
    KernelParameterCheck,
)


class TestConfigLoader:
    def test_load_valid_policy(self, tmp_path: Path, sample_policy, sample_schema):
        policy_file = tmp_path / 'policy.json'
        schema_file = tmp_path.parent / 'config' / 'policy_schema.json'
        schema_file.parent.mkdir(parents=True, exist_ok=True)
        schema_file.write_text(json.dumps(sample_schema), encoding='utf-8')
        policy_file.write_text(json.dumps(sample_policy), encoding='utf-8')

        result = ConfigLoader.load(str(policy_file))
        assert result['policy_name'] == 'test_policy'
        assert len(result['controls']) == 1

    def test_load_missing_file(self):
        with pytest.raises(FileNotFoundError):
            ConfigLoader.load('/nonexistent/policy.json')

    def test_load_invalid_json(self, tmp_path: Path):
        f = tmp_path / 'bad.json'
        f.write_text('not json', encoding='utf-8')
        with pytest.raises(json.JSONDecodeError):
            ConfigLoader.load(str(f))


class TestCheckRegistry:
    def test_registry_has_all_types(self):
        assert 'file_parameter' in CHECK_REGISTRY
        assert 'file_content' in CHECK_REGISTRY
        assert 'service_status' in CHECK_REGISTRY
        assert 'file_permission' in CHECK_REGISTRY
        assert 'kernel_parameter' in CHECK_REGISTRY

    def test_registry_classes(self):
        assert CHECK_REGISTRY['file_parameter'] is FileParameterCheck
        assert CHECK_REGISTRY['file_content'] is FileContentCheck
        assert CHECK_REGISTRY['service_status'] is ServiceStatusCheck
        assert CHECK_REGISTRY['file_permission'] is FilePermissionCheck
        assert CHECK_REGISTRY['kernel_parameter'] is KernelParameterCheck


class TestScannerEngine:
    def test_raises_unknown_type(self):
        policy = {
            "policy_name": "test",
            "version": "1.0",
            "controls": [{
                "id": "X",
                "type": "unknown_type",
                "description": "bad",
            }]
        }
        # Direct test of _map_control_to_check
        engine = ScannerEngine.__new__(ScannerEngine)
        with pytest.raises(ValueError, match='Unknown check type'):
            engine._map_control_to_check(policy['controls'][0])

    def test_file_parameter_mapping(self):
        engine = ScannerEngine.__new__(ScannerEngine)
        control = {
            "id": "5.2.10",
            "type": "file_parameter",
            "file_path": "/etc/ssh/sshd_config",
            "parameter": "PermitRootLogin",
            "expected_value": "no",
        }
        check = engine._map_control_to_check(control)
        assert isinstance(check, FileParameterCheck)
        assert check.file_path == "/etc/ssh/sshd_config"
        assert check.parameter == "PermitRootLogin"
        assert check.expected_value == "no"

    def test_file_content_mapping(self):
        engine = ScannerEngine.__new__(ScannerEngine)
        control = {
            "id": "1.2.1",
            "type": "file_content",
            "file_path": "/etc/passwd",
            "pattern": "^root:",
        }
        check = engine._map_control_to_check(control)
        assert isinstance(check, FileContentCheck)
        assert check.pattern == "^root:"

    def test_service_status_mapping(self):
        engine = ScannerEngine.__new__(ScannerEngine)
        control = {
            "id": "2.1.1",
            "type": "service_status",
            "service_name": "sshd",
            "state": "running",
        }
        check = engine._map_control_to_check(control)
        assert isinstance(check, ServiceStatusCheck)
        assert check.service_name == "sshd"

    def test_file_permission_mapping(self):
        engine = ScannerEngine.__new__(ScannerEngine)
        control = {
            "id": "1.1.9",
            "type": "file_permission",
            "file_path": "/etc/passwd",
            "expected_mode": "644",
        }
        check = engine._map_control_to_check(control)
        assert isinstance(check, FilePermissionCheck)
        assert check.expected_mode == "644"

    def test_kernel_parameter_mapping(self):
        engine = ScannerEngine.__new__(ScannerEngine)
        control = {
            "id": "3.1.1",
            "type": "kernel_parameter",
            "parameter": "net.ipv4.ip_forward",
            "expected_value": "0",
        }
        check = engine._map_control_to_check(control)
        assert isinstance(check, KernelParameterCheck)
        assert check.parameter == "net.ipv4.ip_forward"

    def test_run_with_mocked_checks(self, tmp_path: Path, mocker):
        policy = {
            "policy_name": "test",
            "version": "1.0",
            "controls": [{
                "id": "TEST_01",
                "type": "file_parameter",
                "description": "test check",
                "file_path": str(tmp_path / "dummy.conf"),
                "parameter": "Key",
                "expected_value": "Value",
            }]
        }
        policy_file = tmp_path / "policy.json"
        policy_file.write_text(json.dumps(policy), encoding='utf-8')

        config_file = tmp_path / "dummy.conf"
        config_file.write_text("Key Value\n", encoding='utf-8')

        engine = ScannerEngine(policy_path=str(policy_file))
        results = engine.run()
        assert len(results) == 1
        assert results[0]['id'] == 'TEST_01'
        assert results[0]['status'] == 'pass'

    def test_run_handles_errors(self, tmp_path: Path):
        policy = {
            "policy_name": "test",
            "version": "1.0",
            "controls": [{
                "id": "BAD_01",
                "type": "file_parameter",
                "description": "missing file",
                "file_path": "/nonexistent/file.conf",
                "parameter": "Key",
                "expected_value": "Val",
            }]
        }
        policy_file = tmp_path / "policy.json"
        policy_file.write_text(json.dumps(policy), encoding='utf-8')

        engine = ScannerEngine(policy_path=str(policy_file))
        results = engine.run()
        assert len(results) == 1
        assert results[0]['status'] == 'error'
