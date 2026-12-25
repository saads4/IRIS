"""
GET  /automation/modes          — which paper-trading modes are available
POST /automate/strategy         — deploy a raw StrategySpec (local simulation)
POST /automate/{run_id}         — deploy the trader's or expert's strategy of a run
GET  /deployments[/{id}]        — list deployments / one in full
POST /deployments/{id}/sync     — re-evaluate now
POST /deployments/{id}/stop     — stop
"""
from datetime import datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ValidationError
from sqlmodel import Session, select

from app.api.deps import get_run_or_404
from app.automation import alpaca, service
from app.db import get_session
from app.models import Deployment
from app.nlp.schema import StrategySpec

router = APIRouter()


class DeployRequest(BaseModel):
    mode: Literal["simulation", "alpaca_paper"] = "simulation"
    use_expert: bool = False


def _utc(value: Optional[datetime]) -> Optional[str]:
    return f"{value.isoformat()}Z" if value else None


def _summary(d: Deployment) -> dict:
    snap = d.snapshot or {}
    capital = d.spec["initial_capital"]
    equity = snap.get("equity", capital)
    return {
        "id": d.id, "run_id": d.run_id, "mode": d.mode, "strategy": d.strategy, "status": d.status,
        "asset": d.asset, "rules": d.spec.get("parsed_rules_text", ""), "expert_type": d.spec["strategy_type"],
        "initial_capital": capital, "equity": equity, "return_pct": equity / capital - 1,
        "currency": snap.get("currency") or "USD", "as_of": snap.get("as_of"), "cash": snap.get("cash"),
        "position_qty": snap.get("position_qty"), "last_price": snap.get("last_price"),
        "trade_count": len(snap.get("trades", [])),
        "created_at": _utc(d.created_at), "last_synced_at": _utc(d.last_synced_at), "last_error": d.last_error,
    }


def _detail(d: Deployment) -> dict:
    snap = d.snapshot or {}
    return {**_summary(d), "dates": snap.get("dates", []),
            "equity_curve": snap.get("equity_curve", []), "trades": snap.get("trades", [])}


def _get(session: Session, deployment_id: str) -> Deployment:
    deployment = session.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=404, detail=f"Deployment '{deployment_id}' not found")
    return deployment


def _deploy(session: Session, spec: StrategySpec, **options) -> dict:
    try:
        deployment = service.deploy(session, spec, **options)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except alpaca.BrokerError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return _detail(service.sync(session, deployment))


@router.get("/automation/modes")
def automation_modes():
    return {"simulation": True, "alpaca_paper": alpaca.is_configured()}


# Declared before /automate/{run_id}, which would otherwise match it.
@router.post("/automate/strategy")
def automate_from_spec(spec: StrategySpec, session: Session = Depends(get_session)):
    return _deploy(session, spec)


@router.post("/automate/{run_id}")
def automate_from_run(run_id: str, req: DeployRequest, session: Session = Depends(get_session)):
    record = get_run_or_404(session, run_id)
    try:
        spec = StrategySpec(**record.payload["strategy_spec"])
    except (KeyError, ValidationError):
        raise HTTPException(status_code=400, detail="This run was saved by an older version. Run it again to automate it.")
    return _deploy(session, spec, mode=req.mode, use_expert=req.use_expert, run_id=run_id)


@router.get("/deployments")
def list_deployments(session: Session = Depends(get_session)):
    rows = session.exec(select(Deployment).order_by(Deployment.created_at.desc())).all()
    return [_summary(d) for d in rows]


@router.get("/deployments/{deployment_id}")
def get_deployment(deployment_id: str, session: Session = Depends(get_session)):
    return _detail(_get(session, deployment_id))


@router.post("/deployments/{deployment_id}/sync")
def sync_deployment(deployment_id: str, session: Session = Depends(get_session)):
    return _detail(service.sync(session, _get(session, deployment_id)))


@router.post("/deployments/{deployment_id}/stop")
def stop_deployment(deployment_id: str, session: Session = Depends(get_session)):
    try:
        return _detail(service.stop(session, _get(session, deployment_id)))
    except alpaca.BrokerError as e:
        raise HTTPException(status_code=502, detail=str(e))
