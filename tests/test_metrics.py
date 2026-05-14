from core.metrics import compute_metrics, _category_for, CATEGORY_LABELS


class TestCategoryFor:
    def test_uses_type_field(self):
        assert _category_for({'type': 'file_parameter'}) == 'file_parameter'

    def test_falls_back_to_control_type(self):
        assert _category_for({'control_type': 'kernel_parameter'}) == 'kernel_parameter'

    def test_unknown_when_missing(self):
        assert _category_for({}) == 'unknown'


class TestComputeMetrics:
    def test_all_pass(self):
        results = [
            {'id': 'C1', 'status': 'pass', 'type': 'file_parameter'},
            {'id': 'C2', 'status': 'pass', 'type': 'kernel_parameter'},
        ]
        m = compute_metrics(results)
        assert m['score'] == 100.0
        assert m['passed'] == 2
        assert m['failed'] == 0
        assert m['total'] == 2

    def test_mixed_results(self):
        results = [
            {'id': 'C1', 'status': 'pass', 'type': 'file_parameter'},
            {'id': 'C2', 'status': 'fail', 'type': 'file_parameter'},
            {'id': 'C3', 'status': 'error', 'type': 'kernel_parameter'},
        ]
        m = compute_metrics(results)
        assert m['score'] == 50.0
        assert m['passed'] == 1
        assert m['failed'] == 1
        assert m['errored'] == 1
        assert m['total'] == 3

    def test_all_error_returns_zero_score(self):
        results = [
            {'id': 'C1', 'status': 'error', 'type': 'file_parameter'},
        ]
        m = compute_metrics(results)
        assert m['score'] == 0.0
        assert m['evaluable'] == 0

    def test_category_breakdown(self):
        results = [
            {'id': 'C1', 'status': 'pass', 'type': 'file_parameter'},
            {'id': 'C2', 'status': 'fail', 'type': 'file_parameter'},
            {'id': 'C3', 'status': 'pass', 'type': 'kernel_parameter'},
        ]
        m = compute_metrics(results)
        cats = {c['category']: c for c in m['categories']}
        assert cats['file_parameter']['score'] == 50.0
        assert cats['file_parameter']['passed'] == 1
        assert cats['file_parameter']['failed'] == 1
        assert cats['kernel_parameter']['score'] == 100.0
        assert cats['kernel_parameter']['passed'] == 1

    def test_category_labels(self):
        results = [
            {'id': 'C1', 'status': 'pass', 'type': 'service_status'},
        ]
        m = compute_metrics(results)
        assert m['categories'][0]['label'] == 'System Services'

    def test_empty_results(self):
        m = compute_metrics([])
        assert m['total'] == 0
        assert m['score'] == 0.0
        assert m['categories'] == []
