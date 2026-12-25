"""
Deterministic strategy parser, used when no LLM is configured or it fails.

The prompt is split into entry and exit clauses. Each clause is scanned for
operands (indicators, price, numbers) and comparison operators, which are then
paired up. Anything that is not understood is reported, never guessed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

NUM = r"(\d+(?:\.\d+)?)"

# ── Settings written in the prompt ──────────────────────────────────────────

_DATE_RANGE = re.compile(
    r"(?:date\s+range\s*:?\s*|from\s+|between\s+)?(\d{4}-\d{2}-\d{2})\s*(?:to|until|through|and|–|—|-|→)\s*(\d{4}-\d{2}-\d{2})", re.I)
_MONEY = r"(?:[$₹€]|rs\.?|inr|usd)?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|m|million|lakhs?|crores?)?\b"
_CAPITAL = re.compile(r"(?:initial\s+|starting\s+)?capital\s*(?:of|:|=|is)?\s*" + _MONEY, re.I)
_CAPITAL_REV = re.compile(r"[$₹€]\s*(\d[\d,]*(?:\.\d+)?)\s*(k|m|million|lakhs?|crores?)?\s*(?:of\s+)?(?:initial\s+|starting\s+)?capital", re.I)
_SCALE = {"k": 1e3, "m": 1e6, "million": 1e6, "lakh": 1e5, "lakhs": 1e5, "crore": 1e7, "crores": 1e7}


def _cost_patterns(word: str) -> tuple[re.Pattern, re.Pattern]:
    return (re.compile(NUM + r"\s*(bps|%)\s*" + word, re.I),
            re.compile(word + r"\s*(?:of|:|=|is)?\s*" + NUM + r"\s*(bps|%)", re.I))


_COSTS = {"commission_bps": _cost_patterns("commission"), "slippage_bps": _cost_patterns("slippage")}

_NOT_TICKERS = {
    "SMA", "EMA", "MA", "RSI", "MACD", "ATR", "VWAP", "TWAP", "OBV", "BUY", "SELL", "LONG", "SHORT",
    "AND", "OR", "NOT", "USD", "INR", "EUR", "WHEN", "IF", "THE", "GO", "ON", "AT", "TO", "IN", "IS",
    "GARCH", "HMM", "EXIT", "ENTER", "ENTRY", "STOP", "LOSS", "USE", "CAGR", "ETF", "NSE", "BSE",
    "ABOVE", "BELOW", "CROSS", "CROSSES", "PRICE", "CLOSE", "BPS", "DAY", "WITH", "FOR", "OF", "AI",
    "VAR", "ATM", "OTM", "ITM", "BB", "IRIS", "TP", "SL", "NYSE", "NASDAQ", "RUN",
}
_TICKER = r"([A-Z][A-Z0-9&]{0,14}(?:[.-][A-Z]{1,4})?)\b"
_TICKER_AFTER_VERB = re.compile(r"\b(?i:buy|long|purchase|accumulate|trade|hold|on|for|in)\s+(?:(?i:shares\s+of|the)\s+)?" + _TICKER)
_TICKER_ANY = re.compile(r"(?<![\w.])" + r"([A-Z][A-Z0-9&]{1,14}(?:[.-][A-Z]{1,4})?)\b")


def extract_settings(prompt: str) -> tuple[dict[str, Any], str]:
    """Return (settings found in the prompt, prompt with those phrases removed)."""
    found: dict[str, Any] = {}
    text = prompt

    if m := _DATE_RANGE.search(text):
        found["start_date"], found["end_date"] = m.group(1), m.group(2)
        text = text.replace(m.group(0), " ")
    for pattern in (_CAPITAL, _CAPITAL_REV):
        if m := pattern.search(text):
            found["initial_capital"] = (
                float(m.group(1).replace(",", "")) * _SCALE.get((m.group(2) or "").lower(), 1))
            text = text.replace(m.group(0), " ")
            break
    for name, patterns in _COSTS.items():
        for pattern in patterns:
            if m := pattern.search(text):
                value = float(m.group(1))
                found[name] = value * 100 if m.group(2) == "%" else value
                text = text.replace(m.group(0), " ")
                break
    for pattern in (_TICKER_AFTER_VERB, _TICKER_ANY):
        ticker = next((t for t in pattern.findall(text) if t not in _NOT_TICKERS), None)
        if ticker:
            found["asset"] = ticker
            # Tickers may contain digits (NIFTY50); they must not be read as numbers.
            text = re.sub(rf"(?<!\w){re.escape(ticker)}(?!\w)", " ", text)
            break
    return found, text


# ── Clause splitting ────────────────────────────────────────────────────────

_ENTRY_WORDS = r"buy|go\s+long|long|enter|entry|purchase|accumulate"
_EXIT_WORDS = r"sell|exit|close\s+(?:the\s+)?(?:position|trade)|liquidate|get\s+out"
_CLAUSE = re.compile(rf"\b(?:(?P<entry>{_ENTRY_WORDS})|(?P<exit>{_EXIT_WORDS}))\b", re.I)
_SENTENCE = re.compile(r"[.;\n]+(?=\s|$)|,\s*(?=(?:when|if)\b)", re.I)
_UNSUPPORTED = re.compile(r"\b(?:go(?:es|ing)?\s+short|short[\s-]*sell\w*|sell\s+short|short\s+(?-i:[A-Z]{2,})|pairs?\s+trad\w+)", re.I)


def _clauses(text: str) -> list[tuple[str, str]]:
    """Split into [("entry" | "exit", clause text), ...]."""
    out: list[tuple[str, str]] = []
    mode = "entry"
    for sentence in _SENTENCE.split(text):
        if not sentence or not sentence.strip():
            continue
        marks = list(_CLAUSE.finditer(sentence))
        if not marks:
            out.append((mode, sentence))       # continues the previous clause
            continue
        # "When RSI < 30, buy": text before the first verb belongs to that verb.
        start = 0
        for i, mark in enumerate(marks):
            mode = "entry" if mark.group("entry") else "exit"
            end = marks[i + 1].start() if i + 1 < len(marks) else len(sentence)
            out.append((mode, sentence[start:end]))
            start = end
    return out


# ── Stops and targets ───────────────────────────────────────────────────────

_STOP = r"stop(?:[\s-]*loss)?"
_TRAILING = [re.compile(NUM + rf"\s*%\s*trailing(?:\s*{_STOP})?", re.I),
             re.compile(rf"trailing\s*{_STOP}\s*(?:of|at|:)?\s*{NUM}\s*%", re.I)]
_STOP_LOSS = [re.compile(rf"{_STOP}\s*(?:of|at|:|is)?\s*-?{NUM}\s*%", re.I),
              re.compile(NUM + rf"\s*%\s*{_STOP}", re.I)]
_TAKE_PROFIT = [re.compile(rf"(?:take[\s-]*profit|profit\s+target)\s*(?:of|at|:|is)?\s*\+?{NUM}\s*%", re.I),
                re.compile(NUM + r"\s*%\s*(?:take[\s-]*profit|profit(?:\s+target)?)", re.I)]
_MORE = r"\s*(?:by\s+|of\s+|exceeds?\s+|reaches\s+|is\s+)?(?:more\s+than\s+|over\s+)?-?"
# Plain "drops 5%" only means a stop inside an exit clause.
_EXIT_DROP = [re.compile(r"(?:drops?|falls?|declines?|loses?|loss(?:es)?|down)" + _MORE + NUM + r"\s*%", re.I)]
_EXIT_RISE = [re.compile(r"(?:rises?|gains?|up|profits?|increases?)" + _MORE + NUM + r"\s*%", re.I)]


def _cond(indicator: str, operator: str, value: Any, params: dict | None = None) -> dict:
    return {"indicator": indicator, "params": params or {}, "operator": operator, "value": value}


def _take(patterns: list[re.Pattern], text: str, make) -> tuple[list[dict], str]:
    found = []
    for pattern in patterns:
        for m in pattern.finditer(text):
            found.append(make(float(m.group(1)) / 100))
        text = pattern.sub(" ", text)
    return found, text


def _extract_stops(text: str) -> tuple[list[dict], str]:
    trailing, text = _take(_TRAILING, text, lambda p: _cond("TRAILING_STOP", ">=", p))
    stops, text = _take(_STOP_LOSS, text, lambda p: _cond("POSITION_PNL", "<", -p))
    targets, text = _take(_TAKE_PROFIT, text, lambda p: _cond("POSITION_PNL", ">", p))
    return trailing + stops + targets, text


# ── Indicator conditions ────────────────────────────────────────────────────

@dataclass
class _Token:
    kind: str            # "operand" | "number" | "op" | "event" | "and" | "or"
    value: Any
    text: str
    used: bool = False


def _ind(name: str, **params) -> dict:
    return {"indicator": name, "params": params}


def _ma(kind: str | None, window: str) -> dict:
    exponential = bool(kind) and kind.lower().startswith("e")
    return _ind("EMA" if exponential else "SMA", window=int(window))


_MA_NAME = r"(SMA|EMA|DMA|MA|(?:simple\s+|exponential\s+)?moving\s+average)s?"
_SCANNER: list[tuple[re.Pattern, Any]] = [(re.compile(p, re.I), f) for p, f in [
    (r"golden\s+cross", lambda m: ("event", _cond("SMA", "crosses_above", _ind("SMA", window=200), {"window": 50}))),
    (r"death\s+cross", lambda m: ("event", _cond("SMA", "crosses_below", _ind("SMA", window=200), {"window": 50}))),
    (r"(\d+)\s*(?:/|-|and)\s*(\d+)[\s-]*(?:day|period)?\s*" + _MA_NAME + r"\s+cross(?:over|es)?(?!\w|\s+(?:above|below|over|under))",
     lambda m: ("event", _cond(_ma(m[3], m[1])["indicator"], "crosses_above", _ma(m[3], m[2]), {"window": int(m[1])}))),
    (r"(\d+)[\s-]*(?:days?|d|period|bar)?[\s-]*" + _MA_NAME + r"\b", lambda m: ("operand", _ma(m[2], m[1]))),
    (_MA_NAME + r"\s*\(?\s*(\d+)\s*\)?", lambda m: ("operand", _ma(m[1], m[2]))),
    (r"(?:(\d+)[\s-]*(?:day|period)[\s-]*)?RSI(?:\s*\(\s*(\d+)\s*\))?",
     lambda m: ("operand", _ind("RSI", period=int(m[1] or m[2] or 14)))),
    (r"MACD\s+line", lambda m: ("operand", _ind("MACD_LINE"))),
    (r"(?:MACD\s+)?signal(?:\s+line)?", lambda m: ("operand", _ind("MACD_SIGNAL"))),
    (r"MACD(?:\s+histogram)?", lambda m: ("operand", _ind("MACD"))),
    (r"bollinger[\s-]*bands?[\s-]*width|band[\s-]*width", lambda m: ("operand", _ind("BOLLINGER_WIDTH"))),
    (r"upper\s+(?:bollinger\s*)?bands?", lambda m: ("operand", _ind("BOLLINGER_UPPER"))),
    (r"lower\s+(?:bollinger\s*)?bands?", lambda m: ("operand", _ind("BOLLINGER_LOWER"))),
    (r"stochastic(?:\s+oscillator)?(?:\s*%?K)?", lambda m: ("operand", _ind("STOCHASTIC"))),
    (r"(?:(\d+)[\s-]*(?:day|period)[\s-]*)?ATR(?:\s*\(\s*(\d+)\s*\))?",
     lambda m: ("operand", _ind("ATR", period=int(m[1] or m[2] or 14)))),
    (r"VWAP", lambda m: ("operand", _ind("VWAP"))),
    (r"OBV|on[\s-]balance\s+volume", lambda m: ("operand", _ind("OBV"))),
    (r"(?:is\s+)?oversold", lambda m: ("event", "oversold")),
    (r"(?:is\s+)?overbought", lambda m: ("event", "overbought")),
    (r"(?:turns|becomes|goes|is|flips)\s+(?:positive|bullish)", lambda m: ("event", "positive")),
    (r"(?:turns|becomes|goes|is|flips)\s+(?:negative|bearish)", lambda m: ("event", "negative")),
    (r"cross(?:es|ed|ing)?\s*(?:back\s+)?(?:above|over|up(?:wards)?(?:\s+through)?)", lambda m: ("op", "crosses_above")),
    (r"cross(?:es|ed|ing)?\s*(?:back\s+)?(?:below|under|down(?:wards)?(?:\s+through)?)", lambda m: ("op", "crosses_below")),
    (r">=|at\s+least", lambda m: ("op", ">=")),
    (r"<=|at\s+most", lambda m: ("op", "<=")),
    (r">|greater\s+than|more\s+than|exceeds?|above|over(?!\w)", lambda m: ("op", ">")),
    (r"<|less\s+than|below|under(?!\w)", lambda m: ("op", "<")),
    (r"touch(?:es)?|hits?|reach(?:es)?", lambda m: ("op", "touch")),
    (r"(?:closing\s+)?price|closes?", lambda m: ("operand", _ind("PRICE"))),
    (r"[$₹]?(\d+(?:\.\d+)?)\s*(%)?", lambda m: ("number", float(m[1]) / 100 if m[2] else float(m[1]))),
    (r"\band\b", lambda m: ("and", None)),
    (r"\bor\b", lambda m: ("or", None)),
]]


def _scan(text: str) -> list[_Token]:
    tokens, pos = [], 0
    while pos < len(text):
        at_word_start = pos == 0 or not (text[pos - 1].isalnum() and text[pos].isalnum())
        if at_word_start:
            for pattern, build in _SCANNER:
                m = pattern.match(text, pos)
                if m and m.end() > pos and not (
                    m.end() < len(text) and text[m.end() - 1].isalpha() and text[m.end()].isalpha()
                ):
                    kind, value = build(m)
                    tokens.append(_Token(kind, value, m.group(0).strip()))
                    pos = m.end()
                    break
            else:
                pos += 1
            continue
        pos += 1
    return tokens


_EVENT_RULES = {
    # indicator -> (oversold, overbought) thresholds
    "RSI": (30.0, 70.0), "STOCHASTIC": (20.0, 80.0),
}


def _pair_conditions(tokens: list[_Token], subject: _Token | None = None) -> tuple[list[dict], list[str]]:
    """`subject` is what "it" refers to: the last indicator of the previous clause."""
    conditions: list[dict] = []
    left: _Token | None = None

    for i, tok in enumerate(tokens):
        if tok.kind == "operand":
            if not tok.used:
                left = tok
        elif tok.kind == "event":
            if isinstance(tok.value, dict):
                conditions.append(tok.value)
                tok.used = True
                continue
            left = left or subject
            if left is None:
                continue
            ind = left.value["indicator"]
            if tok.value in ("oversold", "overbought") and ind in _EVENT_RULES:
                low, high = _EVENT_RULES[ind]
                op, val = ("<", low) if tok.value == "oversold" else (">", high)
            elif tok.value in ("positive", "negative") and ind.startswith("MACD"):
                op, val = ("crosses_above" if tok.value == "positive" else "crosses_below"), 0.0
            else:
                continue
            conditions.append(_cond(ind, op, val, left.value["params"]))
            left.used = tok.used = True
        elif tok.kind == "op":
            right = next((t for t in tokens[i + 1:i + 2] if t.kind in ("operand", "number")), None)
            if right is None:
                continue
            lhs = left.value if left else _ind("PRICE")
            rhs = right.value
            op = tok.value
            if op == "touch":
                lower = isinstance(rhs, dict) and rhs["indicator"] == "BOLLINGER_LOWER"
                op = "<=" if lower else ">="
            if lhs["indicator"] == "MACD" and isinstance(rhs, dict) and rhs["indicator"] == "MACD_SIGNAL":
                rhs = 0.0      # MACD here is the histogram: line minus signal
            conditions.append(_cond(lhs["indicator"], op, rhs, lhs["params"]))
            tok.used = right.used = True
            if left:
                left.used = True

    ignored = [t.text for t in tokens
               if not t.used and t.kind in ("operand", "number", "event") and t.text.lower() not in ("price", "close", "closes")]
    return conditions, ignored


def _logic(tokens: list[_Token], default: str) -> str:
    kinds = {t.kind for t in tokens}
    if "or" in kinds and "and" not in kinds:
        return "any"
    if "and" in kinds and "or" not in kinds:
        return "all"
    return default


# ── Expert classification ───────────────────────────────────────────────────

_EXPERT_WORDS = [
    ("risk_analysis", r"risk|monte\s+carlo|var|garch|stress"),
    ("derivatives", r"options?|calls?|puts?|greeks?|delta|straddle|derivatives?"),
    ("portfolio", r"portfolio|allocat\w*|rebalanc\w*|diversif\w*|efficient\s+frontier"),
    ("fixed_income", r"bonds?|yields?|duration|interest\s+rates?|treasur\w+|gilts?"),
    ("microstructure", r"vwap|twap|execution|regimes?|market\s+impact|order\s+flow"),
]


def classify_expert(prompt: str) -> str:
    for name, words in _EXPERT_WORDS:
        if re.search(rf"\b(?:{words})\b", prompt, re.I):
            return name
    return "alpha_signal"


# ── Public entry point ──────────────────────────────────────────────────────

def reject_unsupported(prompt: str) -> None:
    if m := _UNSUPPORTED.search(prompt):
        raise ValueError(
            f"'{m.group(0).strip()}' is not supported: your strategy is simulated long-only on one symbol. "
            "Describe a buy rule and a sell rule for a single asset, and choose the "
            "Alpha & Signal expert if you want a pairs-trading benchmark."
        )


def parse_rules(text: str) -> dict:
    """Parse entry/exit rules from text that `extract_settings` already cleaned."""
    buckets: dict[str, list[dict]] = {"entry": [], "exit": []}
    logic = {"entry": "all", "exit": "any"}
    warnings: list[str] = []

    subject: _Token | None = None

    stops, text = _extract_stops(text)
    for mode, clause in _clauses(text):
        if mode == "exit":
            drops, clause = _take(_EXIT_DROP, clause, lambda p: _cond("POSITION_PNL", "<", -p))
            rises, clause = _take(_EXIT_RISE, clause, lambda p: _cond("POSITION_PNL", ">", p))
            stops += drops + rises
        tokens = _scan(clause)
        conditions, ignored = _pair_conditions(tokens, subject)
        subject = next((t for t in reversed(tokens) if t.kind == "operand"), subject)
        if len(conditions) > 1:
            logic[mode] = _logic(tokens, logic[mode])
        buckets[mode] += conditions
        if ignored:
            warnings.append(f"Not understood and ignored in the {mode} rule: {', '.join(ignored)}")

    understood = bool(buckets["entry"]) + bool(buckets["exit"] or stops)
    return {
        "entry_conditions": buckets["entry"],
        "exit_conditions": buckets["exit"] + stops,
        "entry_logic": logic["entry"],
        "exit_logic": logic["exit"],
        "warnings": warnings,
        "confidence": round(max(0.2, 0.3 + 0.3 * understood - 0.1 * len(warnings)), 2),
    }
