"""Which daily bars are final."""
from __future__ import annotations

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import pandas as pd

# (timezone, time after which today's bar no longer changes)
_CLOSE = {
    "INR": (ZoneInfo("Asia/Kolkata"), time(15, 45)),
    "USD": (ZoneInfo("America/New_York"), time(16, 15)),
}


def completed_bars(df: pd.DataFrame, currency: str, now: datetime | None = None) -> pd.DataFrame:
    """Drop today's bar while the exchange is still trading."""
    zone, final_after = _CLOSE.get(currency, (timezone.utc, time(23, 59)))
    local = (now or datetime.now(timezone.utc)).astimezone(zone)
    today = pd.Timestamp(local.date())
    return df[df.index <= today] if local.time() >= final_after else df[df.index < today]
