"""
POST /run (alias /backtest) — full pipeline, saved to history.
POST /parse                 — read a prompt without running it (auto-fill).
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import Session

from app.agents.manager import ManagerAgent
from app.db import get_session
from app.models import TearsheetRecord
from app.nlp.schema import RunRequest, StrategySpec, Tearsheet
from app.utils.logger import get_logger

log = get_logger(__name__)
router = APIRouter()

_manager = ManagerAgent()


def _save(session: Session, ts: Tearsheet) -> None:
    session.add(TearsheetRecord(
        run_id=ts.run_id,
        asset=ts.strategy_spec.asset,
        start_date=ts.strategy_spec.start_date,
        end_date=ts.strategy_spec.end_date,
        payload=ts.model_dump(mode="json"),
        trader_sharpe=ts.trader_metrics.sharpe,
        trader_cagr=ts.trader_metrics.cagr,
        trader_max_dd=ts.trader_metrics.max_drawdown,
    ))
    session.commit()


# Plain `def` endpoints run in a worker thread, so a long backtest does not
# block other requests.
@router.post("/backtest", response_model=Tearsheet)
@router.post("/run", response_model=Tearsheet)
def run_strategy(req: RunRequest, session: Session = Depends(get_session)):
    """parse → trader + expert → verify → compare → narrate"""
    try:
        ts = _manager.run(req)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        log.error(f"/run failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal error during the run. Check the backend log.")
    try:
        _save(session, ts)
    except SQLAlchemyError as e:
        session.rollback()
        log.error(f"Run {ts.run_id} could not be saved: {e}")
        ts.strategy_spec.warnings.append("This run could not be saved to history, so it cannot be automated.")
    return ts


@router.post("/parse", response_model=StrategySpec)
def parse_strategy(req: RunRequest):
    """`extracted_fields` lists the settings that were found in the prompt."""
    try:
        return _manager.parse(req, prompt_wins=True)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
