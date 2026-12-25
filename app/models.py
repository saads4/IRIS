"""Database tables."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime
from sqlmodel import JSON, Column, Field, SQLModel


def utcnow() -> datetime:
    """Naive UTC timestamp (SQLite has no timezone support)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class TearsheetRecord(SQLModel, table=True):
    run_id: str = Field(primary_key=True)
    # Kept only so that runs saved while IRIS had user accounts stay intact.
    user_id: Optional[int] = Field(default=None)

    asset: str
    start_date: str
    end_date: str
    payload: dict = Field(sa_column=Column(JSON))

    trader_sharpe: Optional[float] = None
    trader_cagr: Optional[float] = None
    trader_max_dd: Optional[float] = None

    created_at: datetime = Field(sa_type=DateTime, default_factory=utcnow, index=True)


class Deployment(SQLModel, table=True):
    """A strategy approved for paper trading."""
    id: str = Field(primary_key=True)
    run_id: Optional[str] = Field(default=None, index=True)
    mode: str                      # "simulation" | "alpaca_paper"
    strategy: str = "trader"       # "trader" | "expert"
    status: str = Field(default="active", index=True)   # "active" | "stopped"
    asset: str
    spec: dict = Field(sa_column=Column(JSON))
    # Latest account state: equity, cash, position, trades, equity curve
    snapshot: dict = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(sa_type=DateTime, default_factory=utcnow, index=True)
    last_synced_at: Optional[datetime] = Field(default=None, sa_type=DateTime)
    last_error: Optional[str] = None


class BrokerOrder(SQLModel, table=True):
    """An order IRIS sent (or is about to send) to the broker paper account."""
    client_order_id: str = Field(primary_key=True)
    deployment_id: str = Field(index=True)
    broker_order_id: Optional[str] = None
    symbol: str
    side: str                      # "buy" | "sell"
    qty: float
    signal_date: str
    status: str = "pending_submit"
    filled_qty: float = 0.0
    filled_avg_price: Optional[float] = None
    filled_at: Optional[str] = None
    created_at: datetime = Field(sa_type=DateTime, default_factory=utcnow)
