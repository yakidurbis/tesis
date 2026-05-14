import os
import platform
from datetime import datetime

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse

from .db import init_db, query_events, query_scan_results, get_latest_run_ids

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


@app.get('/api/v1/status')
def get_status():
    try:
        latest_ids = get_latest_run_ids(engine, limit=3)
        return JSONResponse({
            'node': platform.node(),
            'hostname': os.uname().nodename if hasattr(os, 'uname') else platform.node(),
            'last_runs': latest_ids,
            'timestamp': datetime.utcnow().isoformat(),
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
