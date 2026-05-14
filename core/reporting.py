"""HTML report generation for compliance dashboards.

Produces a self-contained HTML file with embedded CSS.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .metrics import compute_metrics, CATEGORY_LABELS


def _status_badge(status: str) -> str:
    colors = {'pass': '#22c55e', 'fail': '#ef4444', 'error': '#f59e0b'}
    bg = colors.get(status, '#6b7280')
    return f'<span style="background:{bg};color:#fff;padding:2px 10px;border-radius:10px;font-size:12px">{status.upper()}</span>'


def _score_gauge(score: float) -> str:
    color = '#22c55e' if score >= 80 else ('#f59e0b' if score >= 50 else '#ef4444')
    return f'''<div style="text-align:center;margin:20px 0">
  <div style="width:160px;height:160px;border-radius:50%;background:conic-gradient({color} 0% {score}%, #e5e7eb {score}% 100%);display:flex;align-items:center;justify-content:center;margin:0 auto">
    <div style="width:120px;height:120px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;flex-direction:column">
      <span style="font-size:2.2em;font-weight:700;color:{color}">{score}%</span>
      <span style="font-size:0.75em;color:#6b7280">CIS Score</span>
    </div>
  </div>
</div>'''


def _trend_html(trend: Optional[Dict]) -> str:
    if not trend:
        return '<p style="color:#9ca3af">No hay datos de tendencia aún</p>'
    arrow = {'up': '&#8593;', 'down': '&#8595;', 'stable': '&#8594;'}
    color = {'up': '#22c55e', 'down': '#ef4444', 'stable': '#6b7280'}
    return f'''<p style="font-size:1.1em">
  Score anterior: <strong>{trend["previous_score"]}%</strong>
  <span style="color:{color[trend["direction"]]};margin-left:8px">
    {arrow[trend["direction"]]} {trend["score_change"]:+.1f}%
  </span>
</p>'''


def generate_html_report(
    scan_results: List[Dict],
    output_path: str,
    policy_name: str = 'Unknown',
    policy_version: str = '',
    run_id: Optional[str] = None,
    node: Optional[str] = None,
    trend: Optional[Dict] = None,
    drift_events: Optional[List[Dict]] = None,
) -> str:
    """Generate a self-contained HTML compliance report."""
    metrics = compute_metrics(scan_results)
    timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

    controls_rows = ''
    for r in scan_results:
        cat = r.get('type') or 'unknown'
        label = CATEGORY_LABELS.get(cat, cat)
        status = r.get('status', 'error')
        desc = r.get('description', '')
        cid = r.get('id', '?')
        controls_rows += f'''<tr>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{cid}</td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{desc}</td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb"><span style="background:#f3f4f6;padding:2px 8px;border-radius:4px;font-size:12px">{label}</span></td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{_status_badge(status)}</td>
</tr>'''

    cat_rows = ''
    for cat in metrics['categories']:
        w = cat['score'] if cat['total'] > 0 else 0
        cat_rows += f'''<tr>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{cat['label']}</td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{cat['passed']}/{cat['total']}</td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">
    <div style="background:#e5e7eb;border-radius:8px;height:16px;width:100%">
      <div style="background:#22c55e;border-radius:8px;height:16px;width:{w}%"></div>
    </div>
  </td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;text-align:right">{cat['score']}%</td>
</tr>'''

    drift_rows = ''
    if drift_events:
        for ev in drift_events:
            sev_color = {'high': '#ef4444', 'info': '#3b82f6', 'medium': '#f59e0b'}
            sc = sev_color.get(ev.get('severity', 'medium'), '#6b7280')
            drift_rows += f'''<tr>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{ev.get('control_id', '')}</td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb">{ev.get('old_status', '?')} &rarr; {ev.get('new_status', '?')}</td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb"><span style="background:{sc};color:#fff;padding:2px 10px;border-radius:10px;font-size:12px">{ev.get('severity', '').upper()}</span></td>
  <td style="padding:8px 12px;border-bottom:1px solid #e5e7eb;font-size:13px">{ev.get('diff', '')}</td>
</tr>'''

    if not drift_rows:
        drift_rows = '<tr><td colspan="4" style="padding:20px;text-align:center;color:#9ca3af">No se detectaron eventos de drift</td></tr>'

    html = f'''<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>SCM Security Report — {policy_name}</title>
<style>
* {{ margin:0; padding:0; box-sizing:border-box }}
body {{ font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif; background:#f9fafb; color:#111827; padding:20px }}
.container {{ max-width:960px; margin:0 auto }}
.header {{ background:linear-gradient(135deg,#1e293b,#334155); color:#fff; padding:32px; border-radius:12px; margin-bottom:24px }}
.header h1 {{ font-size:1.5em; margin-bottom:4px }}
.header p {{ color:#94a3b8; font-size:0.9em }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:16px; margin-bottom:24px }}
.card {{ background:#fff; border-radius:10px; padding:20px; box-shadow:0 1px 3px rgba(0,0,0,.08); text-align:center }}
.card .num {{ font-size:2em; font-weight:700 }}
.card .lbl {{ font-size:0.85em; color:#6b7280; margin-top:4px }}
section {{ background:#fff; border-radius:10px; padding:24px; margin-bottom:24px; box-shadow:0 1px 3px rgba(0,0,0,.08) }}
section h2 {{ font-size:1.1em; margin-bottom:16px; color:#374151 }}
table {{ width:100%; border-collapse:collapse }}
th {{ text-align:left; padding:8px 12px; font-size:0.85em; color:#6b7280; border-bottom:2px solid #e5e7eb }}
td {{ font-size:0.9em }}
</style>
</head>
<body>
<div class="container">

<div class="header">
  <h1>&#128202; SCM Security Report</h1>
  <p>{policy_name} v{policy_version} &middot; {node or ''} &middot; {timestamp}</p>
  <p style="margin-top:8px;font-size:0.85em">Run: {run_id or 'N/A'}</p>
</div>

{_score_gauge(metrics['score'])}

<div class="cards">
  <div class="card"><div class="num" style="color:#22c55e">{metrics['passed']}</div><div class="lbl">Passed</div></div>
  <div class="card"><div class="num" style="color:#ef4444">{metrics['failed']}</div><div class="lbl">Failed</div></div>
  <div class="card"><div class="num" style="color:#f59e0b">{metrics['errored']}</div><div class="lbl">Errors</div></div>
  <div class="card"><div class="num" style="color:#3b82f6">{metrics['total']}</div><div class="lbl">Total Controls</div></div>
</div>

<section>
  <h2>&#128200; Trend</h2>
  {_trend_html(trend)}
</section>

<section>
  <h2>&#128202; Category Breakdown</h2>
  <table>
    <thead><tr><th>Category</th><th>Pass/Total</th><th>Progress</th><th style="text-align:right">Score</th></tr></thead>
    <tbody>{cat_rows}</tbody>
  </table>
</section>

<section>
  <h2>&#128203; Controls</h2>
  <table>
    <thead><tr><th>ID</th><th>Description</th><th>Category</th><th>Status</th></tr></thead>
    <tbody>{controls_rows}</tbody>
  </table>
</section>

<section>
  <h2>&#9888; Drift Events</h2>
  <table>
    <thead><tr><th>Control</th><th>Change</th><th>Severity</th><th>Diff</th></tr></thead>
    <tbody>{drift_rows}</tbody>
  </table>
</section>

<p style="text-align:center;color:#9ca3af;font-size:0.8em;margin:32px 0">
  Generated by SCM Security &middot; {timestamp}
</p>

</div>
</body>
</html>'''

    if output_path:
        Path(output_path).write_text(html, encoding='utf-8')
        return str(Path(output_path).resolve())
    return html
