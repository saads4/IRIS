"""Automator: creates, re-evaluates and stops paper-trading deployments."""
from __future__ import annotations

import math
import re
import threading
from datetime import datetime, timezone

from sqlmodel import Session, select

from app.agents.expert import EXPERTS
from app.automation import alpaca
from app.automation.simulation import forward_spec, load_completed, simulate_expert, simulate_trader
from app.engine.indicators import SignalEvaluator
from app.models import BrokerOrder, Deployment, utcnow
from app.nlp.schema import StrategySpec
from app.utils.logger import get_logger, new_run_id

log = get_logger(__name__)

SIMULATION, ALPACA = "simulation", "alpaca_paper"
_FINAL = {"filled", "canceled", "expired", "rejected", "replaced", "done_for_day"}

# Manual and scheduled syncs must not place the same order twice.
_sync_lock = threading.Lock()


# ── Create ──────────────────────────────────────────────────────────────────

def _check_broker_can_trade(spec: StrategySpec, client: alpaca.AlpacaPaperClient) -> None:
    if spec.data_provider != "yfinance" or not re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", spec.asset):
        raise ValueError("Alpaca trades US stocks only. Run the strategy in YFinance mode on a US "
                         "symbol, or use the local simulation.")
    if client.account().get("trading_blocked"):
        raise ValueError("Trading is blocked on this Alpaca paper account.")
    asset = client.asset(spec.asset)
    if not asset or not asset.get("tradable"):
        raise ValueError(f"{spec.asset} is not tradable on Alpaca.")


def deploy(session: Session, spec: StrategySpec, *, mode: str = SIMULATION, use_expert: bool = False,
           run_id: str | None = None, client: alpaca.AlpacaPaperClient | None = None) -> Deployment:
    if use_expert:
        if blocker := EXPERTS[spec.strategy_type].automation_blocker:
            raise ValueError(blocker)
        if mode == ALPACA:
            raise ValueError("Expert strategies change size daily, go short or hold several assets, so they "
                             "run in the local simulation only.")
    if mode == ALPACA:
        if not alpaca.is_configured():
            raise ValueError("Add ALPACA_API_KEY and ALPACA_SECRET_KEY (paper account) to .env and restart the backend.")
        with client or alpaca.AlpacaPaperClient() as broker:
            _check_broker_can_trade(spec, broker)

    deployment = Deployment(
        id=new_run_id(), run_id=run_id, mode=mode, strategy="expert" if use_expert else "trader",
        asset=spec.asset, spec=spec.model_dump(mode="json"),
        snapshot={"equity": spec.initial_capital, "dates": [], "equity_curve": [], "trades": []},
    )
    session.add(deployment)
    session.commit()
    session.refresh(deployment)
    log.info(f"[Automator] Deployed {deployment.id}: {deployment.strategy} on {spec.asset} ({mode})")
    return deployment


# ── Sync ────────────────────────────────────────────────────────────────────

def sync(session: Session, deployment: Deployment, client: alpaca.AlpacaPaperClient | None = None,
         now: datetime | None = None) -> Deployment:
    """Bring one active deployment up to date. Failures are recorded, not raised."""
    with _sync_lock:
        session.refresh(deployment)
        if deployment.status != "active":
            return deployment
        try:
            now = now or datetime.now(timezone.utc)
            deployed_on = deployment.created_at.date()
            spec = forward_spec(StrategySpec(**deployment.spec), deployed_on, now.date())
            if deployment.mode == ALPACA:
                if client is None and not alpaca.is_configured():
                    raise alpaca.BrokerError("Alpaca keys are no longer configured.")
                with client or alpaca.AlpacaPaperClient() as broker:
                    snapshot = _sync_broker(session, deployment, spec, broker, now)
            elif deployment.strategy == "expert":
                snapshot = simulate_expert(spec, deployed_on, now)
            else:
                snapshot = simulate_trader(spec, deployed_on, now)
            deployment.snapshot, deployment.last_error = snapshot, None
        except (ValueError, alpaca.BrokerError) as e:
            deployment.last_error = str(e)
            log.warning(f"[Automator] {deployment.id}: {e}")
        except Exception as e:
            deployment.last_error = "Unexpected error; see the backend log."
            log.error(f"[Automator] {deployment.id}: {e}", exc_info=True)
        deployment.last_synced_at = utcnow()
        session.add(deployment)
        session.commit()
        session.refresh(deployment)
        return deployment


def sync_all(session: Session) -> int:
    active = session.exec(select(Deployment).where(Deployment.status == "active")).all()
    for deployment in active:
        sync(session, deployment)
    return len(active)


# ── Broker mode ─────────────────────────────────────────────────────────────

def _orders(session: Session, deployment_id: str) -> list[BrokerOrder]:
    return list(session.exec(
        select(BrokerOrder).where(BrokerOrder.deployment_id == deployment_id).order_by(BrokerOrder.created_at)
    ).all())


def _record(session: Session, order: BrokerOrder, remote: dict) -> None:
    order.broker_order_id = remote["id"]
    order.status = remote["status"]
    order.filled_qty = float(remote.get("filled_qty") or 0)
    order.filled_avg_price = float(remote["filled_avg_price"]) if remote.get("filled_avg_price") else None
    order.filled_at = remote.get("filled_at")
    session.add(order)
    session.commit()


def _refresh_orders(session: Session, orders: list[BrokerOrder], client: alpaca.AlpacaPaperClient) -> None:
    for order in orders:
        if order.status in _FINAL or order.status == "not_sent":
            continue
        remote = client.order_by_client_id(order.client_order_id)
        if remote:
            _record(session, order, remote)
        elif order.status == "pending_submit":      # IRIS stopped before it reached Alpaca
            order.status = "not_sent"
            session.add(order)
            session.commit()


def _account_from_orders(orders: list[BrokerOrder], capital: float) -> tuple[float, float, float, str | None]:
    """(cash, quantity, average cost, entry date) of this deployment only."""
    cash, qty, avg_cost, entered = capital, 0.0, 0.0, None
    for o in orders:
        if not o.filled_qty or o.filled_avg_price is None:
            continue
        value = o.filled_qty * o.filled_avg_price
        if o.side == "buy":
            avg_cost = (qty * avg_cost + value) / (qty + o.filled_qty)
            qty, cash = qty + o.filled_qty, cash - value
            entered = entered or (o.filled_at or o.signal_date)[:10]
        else:
            qty, cash = qty - o.filled_qty, cash + value
            if qty <= 1e-9:
                qty, avg_cost, entered = 0.0, 0.0, None
    return cash, qty, avg_cost, entered


def _place(session: Session, deployment: Deployment, side: str, qty: float, signal_date: str,
           client: alpaca.AlpacaPaperClient) -> None:
    # The id is derived from the signal, so Alpaca itself rejects a duplicate.
    order_id = f"iris-{deployment.id}-{signal_date}-{side}"
    order = session.get(BrokerOrder, order_id)
    if order and order.status != "not_sent":
        return
    order = order or BrokerOrder(client_order_id=order_id, deployment_id=deployment.id,
                                 symbol=deployment.asset, side=side, qty=qty, signal_date=signal_date)
    order.status, order.qty = "pending_submit", qty
    session.add(order)
    session.commit()       # saved first, so a crash cannot lose track of a sent order
    try:
        remote = client.submit_market_order(deployment.asset, side, qty, order_id)
    except alpaca.BrokerError:
        remote = client.order_by_client_id(order_id)
        if remote is None:
            order.status = "not_sent"
            session.add(order)
            session.commit()
            raise
    _record(session, order, remote)
    log.info(f"[Automator] {deployment.id}: sent {side} {qty:g} {deployment.asset} to Alpaca paper")


def _sync_broker(session: Session, deployment: Deployment, spec: StrategySpec,
                 client: alpaca.AlpacaPaperClient, now: datetime) -> dict:
    df, currency = load_completed(spec, now)
    last = len(df) - 1
    bar_date, price = str(df.index[last].date()), float(df["Close"].iloc[last])

    orders = _orders(session, deployment.id)
    _refresh_orders(session, orders, client)
    cash, qty, avg_cost, entered = _account_from_orders(orders, spec.initial_capital)
    waiting = any(o.status not in _FINAL and o.status != "not_sent" for o in orders)

    # Act only on days that closed after deployment, and never while an order is open.
    if bar_date > deployment.created_at.date().isoformat() and not waiting:
        signals = SignalEvaluator(spec, df)
        if qty > 0:
            since_entry = df["Close"][df.index >= entered]
            peak = float(since_entry.max()) if len(since_entry) else price
            if signals.exit_reason(last, price, avg_cost, peak):
                _place(session, deployment, "sell", qty, bar_date, client)
        elif signals.should_enter(last) or (signals.buy_and_hold and not any(o.filled_qty for o in orders)):
            shares = math.floor(cash * spec.max_position_pct / price)
            if shares < 1:
                raise ValueError(f"{cash * spec.max_position_pct:,.0f} is not enough for one share of {spec.asset}.")
            _place(session, deployment, "buy", shares, bar_date, client)
        orders = _orders(session, deployment.id)
        cash, qty, avg_cost, entered = _account_from_orders(orders, spec.initial_capital)

    equity = round(cash + qty * price, 2)
    previous = deployment.snapshot or {}
    curve = dict(zip(previous.get("dates", []), previous.get("equity_curve", [])))
    if bar_date > deployment.created_at.date().isoformat():
        curve[bar_date] = equity
    return {
        "currency": currency, "as_of": bar_date, "last_price": round(price, 2),
        "equity": equity, "cash": round(cash, 2), "position_qty": qty,
        "avg_cost": round(avg_cost, 2) if qty else None,
        "dates": list(curve), "equity_curve": list(curve.values()),
        "trades": [{
            "date": (o.filled_at or o.signal_date)[:10], "side": o.side.upper(), "status": o.status,
            "quantity": o.filled_qty or o.qty, "price": o.filled_avg_price, "pnl_pct": None,
        } for o in orders],
    }


# ── Stop ────────────────────────────────────────────────────────────────────

def stop(session: Session, deployment: Deployment, client: alpaca.AlpacaPaperClient | None = None) -> Deployment:
    """Stop evaluating. Unfilled broker orders are cancelled; an open position is left as it is."""
    with _sync_lock:
        session.refresh(deployment)
        if deployment.status == "active" and deployment.mode == ALPACA and (client or alpaca.is_configured()):
            with client or alpaca.AlpacaPaperClient() as broker:
                orders = _orders(session, deployment.id)
                _refresh_orders(session, orders, broker)
                for order in orders:
                    if order.status not in _FINAL and order.broker_order_id:
                        broker.cancel_order(order.broker_order_id)
        deployment.status = "stopped"
        session.add(deployment)
        session.commit()
        session.refresh(deployment)
        return deployment
