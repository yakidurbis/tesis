import pytest

from core.drift import _build_diff, _severity_for, compare_runs


class TestBuildDiff:
    def test_basic_key_change(self):
        old = {'detail': {'parameter': 'PermitRootLogin', 'expected': 'no', 'actual': 'no'}}
        new = {'detail': {'parameter': 'PermitRootLogin', 'expected': 'no', 'actual': 'yes'}}
        diff = _build_diff(old, new)
        assert 'actual' in diff
        assert 'no -> yes' in diff

    def test_no_diff(self):
        old = {'detail': {'value': 'x'}}
        new = {'detail': {'value': 'x'}}
        diff = _build_diff(old, new)
        assert diff == '' or diff == 'status: None -> None'

    def test_fallback_to_status(self):
        old = {'status': 'pass'}
        new = {'status': 'fail'}
        diff = _build_diff(old, new)
        assert 'pass -> fail' in diff


class TestSeverityFor:
    def test_pass_to_fail_is_high(self):
        assert _severity_for('fail', 'pass') == 'high'

    def test_fail_to_pass_is_info(self):
        assert _severity_for('pass', 'fail') == 'info'

    def test_error_is_high(self):
        assert _severity_for('error', 'pass') == 'high'

    def test_other_changes_medium(self):
        assert _severity_for('fail', 'error') == 'medium'


class TestCompareRuns:
    def test_no_changes(self):
        prev = [{'id': 'C1', 'status': 'pass', 'description': 'test'}]
        curr = [{'id': 'C1', 'status': 'pass', 'description': 'test'}]
        events = compare_runs(prev, curr)
        assert len(events) == 0

    def test_drift_detected(self):
        prev = [{'id': 'C1', 'status': 'pass', 'description': 'test'}]
        curr = [{'id': 'C1', 'status': 'fail', 'description': 'test'}]
        events = compare_runs(prev, curr)
        assert len(events) == 1
        assert events[0]['control_id'] == 'C1'
        assert events[0]['old_status'] == 'pass'
        assert events[0]['new_status'] == 'fail'
        assert events[0]['severity'] == 'high'

    def test_remediated(self):
        prev = [{'id': 'C1', 'status': 'fail', 'description': 'test'}]
        curr = [{'id': 'C1', 'status': 'pass', 'description': 'test'}]
        events = compare_runs(prev, curr)
        assert len(events) == 1
        assert events[0]['old_status'] == 'fail'
        assert events[0]['new_status'] == 'pass'
        assert events[0]['severity'] == 'info'

    def test_new_control(self):
        prev = []
        curr = [{'id': 'C1', 'status': 'pass', 'description': 'test'}]
        events = compare_runs(prev, curr)
        assert len(events) == 1
        assert events[0]['old_status'] is None
        assert events[0]['severity'] == 'info'

    def test_multiple_changes(self):
        prev = [
            {'id': 'C1', 'status': 'pass', 'description': 'a'},
            {'id': 'C2', 'status': 'fail', 'description': 'b'},
        ]
        curr = [
            {'id': 'C1', 'status': 'fail', 'description': 'a'},
            {'id': 'C2', 'status': 'pass', 'description': 'b'},
        ]
        events = compare_runs(prev, curr)
        assert len(events) == 2
        statuses = {(e['old_status'], e['new_status']) for e in events}
        assert ('pass', 'fail') in statuses
        assert ('fail', 'pass') in statuses
