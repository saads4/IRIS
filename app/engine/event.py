"""
Data classes used by the simulation: Fill, Position.
"""
from dataclasses import dataclass


@dataclass
class Fill:
    date: str
    ticker: str
    side: str
    quantity: float
    fill_price: float
    commission: float
    slippage: float


@dataclass
class Position:
    ticker: str
    quantity: float = 0.0
    avg_cost: float = 0.0
    unrealised_pnl: float = 0.0
    realised_pnl: float = 0.0
