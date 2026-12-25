"""Shared API helpers."""
from fastapi import HTTPException
from sqlmodel import Session

from app.models import TearsheetRecord


def get_run_or_404(session: Session, run_id: str) -> TearsheetRecord:
    record = session.get(TearsheetRecord, run_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return record
