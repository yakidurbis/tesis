from pathlib import Path

from core.reporting import generate_html_report


class TestGenerateHtmlReport:
    def test_returns_html_string_when_no_output_path(self):
        results = [
            {'id': 'C1', 'status': 'pass', 'type': 'file_parameter', 'description': 'test'},
        ]
        html = generate_html_report(results, output_path=None)
        assert isinstance(html, str)
        assert '<!DOCTYPE html>' in html
        assert 'C1' in html
        assert 'CIS Score' in html
        assert '100%' in html

    def test_writes_file_when_output_path_given(self, tmp_path: Path):
        results = [
            {'id': 'C1', 'status': 'fail', 'type': 'kernel_parameter', 'description': 'test fail'},
        ]
        out = tmp_path / 'report.html'
        path = generate_html_report(results, output_path=str(out))
        assert out.exists()
        content = out.read_text(encoding='utf-8')
        assert 'FAIL' in content
        assert 'C1' in content

    def test_drift_events_appear_in_report(self):
        results = [{'id': 'C1', 'status': 'pass', 'type': 'file_parameter', 'description': 'ok'}]
        drift = [
            {'control_id': 'C1', 'old_status': 'pass', 'new_status': 'fail',
             'severity': 'high', 'diff': 'value changed'},
        ]
        html = generate_html_report(results, output_path=None, drift_events=drift)
        assert 'Drift Events' in html
        assert 'high' in html.lower()
        assert 'value changed' in html

    def test_empty_results_still_generates_valid_html(self):
        html = generate_html_report([], output_path=None)
        assert html.startswith('<!DOCTYPE html>')
        assert '0%' in html

    def test_trend_data_included(self):
        results = [{'id': 'C1', 'status': 'pass', 'type': 'file_parameter', 'description': 'x'}]
        trend = {'previous_score': 50.0, 'score_change': 50.0, 'direction': 'up'}
        html = generate_html_report(results, output_path=None, trend=trend)
        assert '50.0%' in html
        assert 'up' in html or '&#8593;' in html
