from datetime import datetime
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


def init_db(path: str = DB_PATH):
    engine = create_engine(path, connect_args={"check_same_thread": False})
    metadata.create_all(engine)
    return engine


def insert_event(engine, node: str, control_id: str, severity: str, diff: str, run_id: Optional[str] = None) -> int:
    with engine.connect() as conn:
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
    with engine.connect() as conn:
        stmt = select([drift_events]).order_by(drift_events.c.created_at.desc()).limit(limit)
        rows = conn.execute(stmt).fetchall()
        return [dict(r) for r in rows]
