import json
import pytest


@pytest.fixture
def sample_policy():
    return {
        "policy_name": "test_policy",
        "version": "1.0",
        "controls": [
            {
                "id": "TEST_01",
                "type": "file_parameter",
                "description": "Test SSH config",
                "file_path": "/fake/sshd_config",
                "parameter": "PermitRootLogin",
                "expected_value": "no",
            }
        ],
    }


@pytest.fixture
def sshd_config_content():
    return """# SSH server configuration
Port 22
PermitRootLogin no
PubkeyAuthentication yes
PasswordAuthentication no
X11Forwarding no
"""


@pytest.fixture
def sample_schema():
    return {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": "SCM Policy Schema",
        "type": "object",
        "required": ["policy_name", "version", "controls"],
        "properties": {
            "policy_name": {"type": "string"},
            "version": {"type": "string"},
            "controls": {
                "type": "array",
                "items": {
                    "type": "object",
                }
            }
        }
    }
