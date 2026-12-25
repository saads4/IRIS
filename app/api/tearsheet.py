"""
GET /tearsheet/{run_id} — one saved tearsheet.
GET /tearsheets         — summaries of all past runs, newest first.
"""
from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from app.api.deps import get_run_or_404
from app.db import get_session
from app.models import TearsheetRecord

router = APIRouter()


@router.get("/tearsheet/{run_id}")
def get_tearsheet(run_id: str, session: Session = Depends(get_session)):
    return get_run_or_404(session, run_id).payload


@router.get("/tearsheets")
def list_tearsheets(session: Session = Depends(get_session)):
    # Payloads can exceed 1 MB each, so only the summary columns are read.
    t = TearsheetRecord
    rows = session.exec(
        select(t.run_id, t.asset, t.start_date, t.end_date, t.trader_sharpe, t.trader_cagr,
               t.trader_max_dd, t.created_at).order_by(t.created_at.desc())
    ).all()
    return [{
        "run_id": r[0], "asset": r[1], "start_date": r[2], "end_date": r[3],
        "sharpe": r[4], "cagr": r[5], "max_drawdown": r[6], "created_at": f"{r[7].isoformat()}Z",
    } for r in rows]
