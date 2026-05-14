import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, List

from sqlalchemy import (
    create_engine, MetaData, Table, Column, Integer, String, Text, DateTime
)
from sqlalchemy.sql import select


DB_PATH = 'sqlite:///db/drift.db'

metadata = MetaData()

drift_events = Table(
    'drift_events', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('node', String(255), nullable=False),
    Column('control_id', String(64), nullable=False),
    Column('severity', String(32), nullable=False),
    Column('diff', Text, nullable=False),
    Column('run_id', String(64), nullable=True),
    Column('created_at', DateTime, default=datetime.utcnow)
)

scan_results = Table(
    'scan_results', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('run_id', String(64), nullable=False),
    Column('node', String(255), nullable=False),
    Column('control_id', String(64), nullable=False),
    Column('control_type', String(64), nullable=True),
    Column('description', String(512), nullable=True),
    Column('status', String(16), nullable=False),
    Column('detail_json', Text, nullable=True),
    Column('policy_version', String(32), nullable=True),
    Column('created_at', DateTime, default=datetime.utcnow)
)


def init_db(path: str = DB_PATH):
    if path.startswith('sqlite:///'):
        db_dir = Path(path[len('sqlite:///'):]).parent
        db_dir.mkdir(parents=True, exist_ok=True)
    engine = create_engine(path, connect_args={"check_same_thread": False})
    metadata.create_all(engine)
    return engine


def _get_connection(engine):
    return engine.connect()


def generate_run_id() -> str:
    return uuid.uuid4().hex[:12]


def insert_scan_result(engine, node: str, control_id: str, control_type: str,
                       description: str, status: str, detail_json: str,
                       run_id: str, policy_version: str = None) -> int:
    with _get_connection(engine) as conn:
        res = conn.execute(scan_results.insert().values(
            run_id=run_id,
            node=node,
            control_id=control_id,
            control_type=control_type,
            description=description,
            status=status,
            detail_json=detail_json,
            policy_version=policy_version,
            created_at=datetime.utcnow()
        ))
        conn.commit()
        return res.inserted_primary_key[0]


def query_scan_results(engine, run_id: str = None, node: str = None,
                       limit: int = 100) -> List[dict]:
    with _get_connection(engine) as conn:
        stmt = select(scan_results).order_by(
            scan_results.c.created_at.desc()).limit(limit)
        if run_id:
            stmt = stmt.where(scan_results.c.run_id == run_id)
        if node:
            stmt = stmt.where(scan_results.c.node == node)
        rows = conn.execute(stmt).fetchall()
        return [r._asdict() for r in rows]



def get_latest_run_ids(engine, node: str = None, limit: int = 5) -> List[str]:
    with _get_connection(engine) as conn:
        stmt = select(scan_results.c.run_id).distinct().order_by(
            scan_results.c.created_at.desc()).limit(limit)
        if node:
            stmt = stmt.where(scan_results.c.node == node)
        rows = conn.execute(stmt).fetchall()
        return [r[0] for r in rows]


def insert_event(engine, node: str, control_id: str, severity: str,
                 diff: str, run_id: Optional[str] = None) -> int:
    with _get_connection(engine) as conn:
        res = conn.execute(drift_events.insert().values(
            node=node,
            control_id=control_id,
            severity=severity,
            diff=diff,
            run_id=run_id,
            created_at=datetime.utcnow()
        ))
        conn.commit()
        return res.inserted_primary_key[0]


def query_events(engine, limit: int = 100) -> List[dict]:
    with _get_connection(engine) as conn:
        stmt = select(drift_events).order_by(
            drift_events.c.created_at.desc()).limit(limit)
        rows = conn.execute(stmt).fetchall()
        return [r._asdict() for r in rows]
