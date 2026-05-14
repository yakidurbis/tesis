import json
import subprocess
import sys
from pathlib import Path

import pytest

import pytest

from core.checks import (
    FileParameterCheck,
    FileContentCheck,
    ServiceStatusCheck,
    FilePermissionCheck,
    KernelParameterCheck,
)


class TestFileParameterCheck:
    def test_parse_key_value_basic(self, sshd_config_content):
        check = FileParameterCheck(
            file_path='/fake/sshd_config',
            parameter='PermitRootLogin',
            expected_value='no',
            control_id='TEST_01',
        )
        mapping = check._parse_key_value(sshd_config_content)
        assert mapping['PermitRootLogin'] == 'no'
        assert mapping['Port'] == '22'
        assert mapping['PubkeyAuthentication'] == 'yes'

    def test_parse_ignores_comments_and_blanks(self, sshd_config_content):
        check = FileParameterCheck(
            file_path='/fake/sshd_config',
            parameter='PermitRootLogin',
            expected_value='no',
        )
        mapping = check._parse_key_value(sshd_config_content)
        assert '#' not in mapping

    def test_run_compliant(self, tmp_path: Path):
        config = tmp_path / 'sshd_config'
        config.write_text('PermitRootLogin no\n', encoding='utf-8')
        check = FileParameterCheck(
            file_path=str(config),
            parameter='PermitRootLogin',
            expected_value='no',
            control_id='TEST_01',
        )
        result = check.run()
        assert result['compliant'] is True
        assert result['actual'] == 'no'

    def test_run_non_compliant(self, tmp_path: Path):
        config = tmp_path / 'sshd_config'
        config.write_text('PermitRootLogin yes\n', encoding='utf-8')
        check = FileParameterCheck(
            file_path=str(config),
            parameter='PermitRootLogin',
            expected_value='no',
            control_id='TEST_01',
        )
        result = check.run()
        assert result['compliant'] is False
        assert result['actual'] == 'yes'

    def test_run_file_not_found(self):
        check = FileParameterCheck(
            file_path='/nonexistent/file',
            parameter='Test',
            expected_value='value',
            control_id='TEST_01',
        )
        with pytest.raises(FileNotFoundError):
            check.run()


class TestFileContentCheck:
    def test_pattern_found(self, tmp_path: Path):
        f = tmp_path / 'test.txt'
        f.write_text('hello world\nfoo bar\n', encoding='utf-8')
        check = FileContentCheck(
            file_path=str(f),
            pattern='hello',
            should_match=True,
            control_id='TEST_02',
        )
        result = check.run()
        assert result['compliant'] is True
        assert result['found'] is True

    def test_pattern_not_found(self, tmp_path: Path):
        f = tmp_path / 'test.txt'
        f.write_text('hello world\n', encoding='utf-8')
        check = FileContentCheck(
            file_path=str(f),
            pattern='goodbye',
            should_match=True,
            control_id='TEST_02',
        )
        result = check.run()
        assert result['compliant'] is False
        assert result['found'] is False

    def test_should_not_match(self, tmp_path: Path):
        f = tmp_path / 'test.txt'
        f.write_text('hello world\n', encoding='utf-8')
        check = FileContentCheck(
            file_path=str(f),
            pattern='goodbye',
            should_match=False,
            control_id='TEST_02',
        )
        result = check.run()
        assert result['compliant'] is True
        assert result['found'] is False

    def test_regex_pattern(self, tmp_path: Path):
        f = tmp_path / 'config.cfg'
        f.write_text('OPTION_A=yes\nOPTION_B=no\n', encoding='utf-8')
        check = FileContentCheck(
            file_path=str(f),
            pattern=r'^OPTION_A=yes$',
            should_match=True,
            control_id='TEST_02',
        )
        result = check.run()
        assert result['compliant'] is True

    def test_file_not_found(self):
        check = FileContentCheck(
            file_path='/nonexistent/file',
            pattern='test',
            control_id='TEST_02',
        )
        result = check.run()
        assert result['compliant'] is False
        assert 'error' in result


class TestServiceStatusCheck:
    def test_run_compliant(self, mocker):
        mock_active = mocker.patch('subprocess.run')
        mock_active.side_effect = [
            subprocess.CompletedProcess([], 0, stdout='active\n', stderr=''),
            subprocess.CompletedProcess([], 0, stdout='enabled\n', stderr=''),
        ]
        check = ServiceStatusCheck(
            service_name='sshd',
            state='active',
            enabled=True,
            control_id='TEST_03',
        )
        result = check.run()
        assert result['compliant'] is True
        assert result['actual_state'] == 'active'
        assert result['actual_enabled'] == 'enabled'

    def test_run_not_running(self, mocker):
        mock_active = mocker.patch('subprocess.run')
        mock_active.side_effect = [
            subprocess.CompletedProcess([], 0, stdout='inactive\n', stderr=''),
            subprocess.CompletedProcess([], 0, stdout='enabled\n', stderr=''),
        ]
        check = ServiceStatusCheck(
            service_name='sshd',
            state='active',
            enabled=True,
            control_id='TEST_03',
        )
        result = check.run()
        assert result['compliant'] is False
        assert result['actual_state'] == 'inactive'


@pytest.mark.skipif(
    sys.platform == 'win32',
    reason='FilePermissionCheck requires Unix-only modules (pwd, grp)',
)
class TestFilePermissionCheck:
    def test_run_compliant(self, mocker, tmp_path: Path):
        f = tmp_path / 'testfile'
        f.write_text('content', encoding='utf-8')

        mocker.patch('core.checks.stat.S_IMODE', return_value=0o644)
        mocker.patch('pwd.getpwuid', return_value=mocker.MagicMock(pw_name='root'))
        mocker.patch('grp.getgrgid', return_value=mocker.MagicMock(gr_name='root'))

        check = FilePermissionCheck(
            file_path=str(f),
            expected_mode='644',
            expected_owner='root',
            expected_group='root',
            control_id='TEST_04',
        )
        result = check.run()
        assert result['compliant'] is True

    def test_file_not_found(self, mocker):
        mocker.patch('pwd.getpwuid', return_value=mocker.MagicMock(pw_name='root'))
        mocker.patch('grp.getgrgid', return_value=mocker.MagicMock(gr_name='root'))
        check = FilePermissionCheck(
            file_path='/nonexistent/file',
            control_id='TEST_04',
        )
        result = check.run()
        assert result['compliant'] is False
        assert 'error' in result


class TestKernelParameterCheck:
    def test_run_compliant(self, mocker):
        mocker.patch('subprocess.run', return_value=subprocess.CompletedProcess(
            ['sysctl', '-n', 'net.ipv4.ip_forward'], 0, stdout='0\n', stderr='',
        ))
        check = KernelParameterCheck(
            parameter='net.ipv4.ip_forward',
            expected_value='0',
            control_id='TEST_05',
        )
        result = check.run()
        assert result['compliant'] is True
        assert result['actual'] == '0'

    def test_run_non_compliant(self, mocker):
        mocker.patch('subprocess.run', return_value=subprocess.CompletedProcess(
            ['sysctl', '-n', 'net.ipv4.ip_forward'], 0, stdout='1\n', stderr='',
        ))
        check = KernelParameterCheck(
            parameter='net.ipv4.ip_forward',
            expected_value='0',
            control_id='TEST_05',
        )
        result = check.run()
        assert result['compliant'] is False
        assert result['actual'] == '1'

    def test_run_sysctl_error(self, mocker):
        mocker.patch('subprocess.run', return_value=subprocess.CompletedProcess(
            ['sysctl', '-n', 'bad.param'], 1, stdout='', stderr='Unknown sysctl',
        ))
        check = KernelParameterCheck(
            parameter='bad.param',
            expected_value='0',
            control_id='TEST_05',
        )
        result = check.run()
        assert result['compliant'] is False
        assert 'error' in result
