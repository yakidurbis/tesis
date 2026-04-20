from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .db import init_db, query_events

app = FastAPI(title='SCM Controller API')
engine = init_db()


@app.get('/api/v1/drift')
def get_drift(limit: int = 100):
    try:
        events = query_events(engine, limit=limit)
        return JSONResponse({'count': len(events), 'events': events})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
