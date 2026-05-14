import json
import os
import platform
from datetime import datetime
from tempfile import NamedTemporaryFile

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse, JSONResponse

from .db import init_db, query_events, query_scan_results, get_latest_run_ids
from core.metrics import compute_metrics, compute_trend
from core.reporting import generate_html_report

app = FastAPI(title='SCM Controller API')
engine = init_db()


@app.get('/api/v1/drift')
def get_drift(limit: int = Query(default=100, le=500)):
    try:
        events = query_events(engine, limit=limit)
        return JSONResponse({'count': len(events), 'events': events})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/api/v1/scans')
def get_scans(run_id: str = None, node: str = None, limit: int = Query(default=100, le=500)):
    try:
        results = query_scan_results(engine, run_id=run_id, node=node, limit=limit)
        return JSONResponse({'count': len(results), 'results': results})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/api/v1/metrics')
def get_metrics(run_id: str = None, node: str = None):
    try:
        if not run_id:
            latest = get_latest_run_ids(engine, node=node, limit=1)
            if not latest:
                return JSONResponse({'error': 'No scans found'}, status_code=404)
            run_id = latest[0]

        results = query_scan_results(engine, run_id=run_id, node=node)
        if not results:
            return JSONResponse({'error': f'No results for run_id={run_id}'}, status_code=404)

        normalized = []
        for r in results:
            normalized.append({
                'id': r.get('control_id'),
                'type': r.get('control_type'),
                'status': r.get('status'),
                'description': r.get('description'),
            })

        metrics = compute_metrics(normalized)
        trend = compute_trend(engine, node or platform.node(), run_id, metrics)

        return JSONResponse({'run_id': run_id, 'metrics': metrics, 'trend': trend})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/api/v1/report')
def get_report(run_id: str = None, node: str = None):
    try:
        if not run_id:
            latest = get_latest_run_ids(engine, node=node, limit=1)
            if not latest:
                return HTMLResponse('<h1>No scans found</h1>', status_code=404)
            run_id = latest[0]

        results = query_scan_results(engine, run_id=run_id, node=node)
        if not results:
            return HTMLResponse(f'<h1>No results for run_id={run_id}</h1>', status_code=404)

        normalized = []
        for r in results:
            normalized.append({
                'id': r.get('control_id'),
                'type': r.get('control_type'),
                'status': r.get('status'),
                'description': r.get('description'),
            })

        metrics = compute_metrics(normalized)
        trend = compute_trend(engine, node or platform.node(), run_id, metrics)
        drift_events = query_events(engine, limit=50)

        html = generate_html_report(
            scan_results=normalized,
            output_path=None,
            policy_name='CIS Benchmark',
            policy_version='1.0',
            run_id=run_id,
            node=node or platform.node(),
            trend=trend,
            drift_events=[dict(e) for e in drift_events],
        )
        return HTMLResponse(content=html)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get('/api/v1/status')
def get_status():
    try:
        latest_ids = get_latest_run_ids(engine, limit=3)
        return JSONResponse({
            'node': platform.node(),
            'last_runs': latest_ids,
            'timestamp': datetime.utcnow().isoformat(),
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
