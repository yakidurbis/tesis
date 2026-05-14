import sys

import pytest

from core.remediation import _group_failing_controls, remediate


class TestGroupFailingControls:
    def test_no_failing(self):
        results = [{'id': 'C1', 'status': 'pass'}]
        policy = {'controls': [{'id': 'C1', 'remediation': {'role': 'ssh'}}]}
        groups = _group_failing_controls(results, policy)
        assert groups == {}

    def test_groups_by_role(self):
        results = [
            {'id': 'C1', 'status': 'fail'},
            {'id': 'C2', 'status': 'fail'},
            {'id': 'C3', 'status': 'fail'},
        ]
        policy = {
            'controls': [
                {'id': 'C1', 'remediation': {'role': 'ssh_hardening'}},
                {'id': 'C2', 'remediation': {'role': 'ssh_hardening'}},
                {'id': 'C3', 'remediation': {'role': 'kernel_hardening'}},
            ]
        }
        groups = _group_failing_controls(results, policy)
        assert set(groups.keys()) == {'ssh_hardening', 'kernel_hardening'}
        assert groups['ssh_hardening'] == ['C1', 'C2']
        assert groups['kernel_hardening'] == ['C3']

    def test_ignores_controls_without_remediation(self):
        results = [{'id': 'C1', 'status': 'fail'}]
        policy = {'controls': [{'id': 'C1'}]}
        groups = _group_failing_controls(results, policy)
        assert groups == {}

    def test_ignores_missing_role(self):
        results = [{'id': 'C1', 'status': 'fail'}]
        policy = {'controls': [{'id': 'C1', 'remediation': {}}]}
        groups = _group_failing_controls(results, policy)
        assert groups == {}


class TestRemediate:
    def test_dry_run_returns_skipped(self):
        results = [{'id': 'C1', 'status': 'fail'}]
        policy = {'controls': [{'id': 'C1', 'remediation': {'role': 'test_role'}}]}
        outcome = remediate(results, policy, dry_run=True)
        assert outcome['total'] == 1
        assert outcome['skipped'] == 1
        assert outcome['remediated'] == 0
        assert len(outcome['details']) == 1
        assert outcome['details'][0]['status'] == 'dry_run'

    def test_no_failing_controls(self):
        results = [{'id': 'C1', 'status': 'pass'}]
        policy = {'controls': [{'id': 'C1', 'remediation': {'role': 'test'}}]}
        outcome = remediate(results, policy, dry_run=True)
        assert outcome['total'] == 0

    def test_dry_run_shows_role_and_controls(self):
        results = [
            {'id': 'C1', 'status': 'fail'},
            {'id': 'C2', 'status': 'fail'},
        ]
        policy = {
            'controls': [
                {'id': 'C1', 'remediation': {'role': 'ssh'}},
                {'id': 'C2', 'remediation': {'role': 'ssh'}},
            ]
        }
        outcome = remediate(results, policy, dry_run=True)
        assert len(outcome['details']) == 1
        assert outcome['details'][0]['role'] == 'ssh'
        assert outcome['details'][0]['control_ids'] == ['C1', 'C2']
