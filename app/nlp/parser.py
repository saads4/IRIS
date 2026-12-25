"""
Translates a plain-English strategy into a StrategySpec.

An LLM is used for the trading rules when one is configured; otherwise (or if
its answer is unusable) the deterministic parser in `rules.py` takes over.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from app.engine.indicators import OPERATORS, POSITION_INDICATORS, SUPPORTED_INDICATORS
from app.llm import complete, llm_available
from app.nlp.rules import classify_expert, extract_settings, parse_rules, reject_unsupported
from app.nlp.schema import ASSET_PATTERN, StrategySpec, StrategyType, TradeCondition
from app.utils.dates import parse_date
from app.utils.logger import get_logger

log = get_logger(__name__)

_PROMPT = (Path(__file__).parent / "prompts" / "parse_strategy.txt").read_text(encoding="utf-8")
_OPERATOR_WORDS = {"crosses_above": "crosses above", "crosses_below": "crosses below"}


def _describe_operand(name: str, params: dict) -> str:
    args = ", ".join(str(v) for v in params.values())
    return f"{name}({args})" if args else name


def describe_condition(c: TradeCondition) -> str:
    if c.indicator == "POSITION_PNL":
        kind = "Stop loss" if float(c.value) < 0 else "Take profit"
        return f"{kind} at {float(c.value):+.1%}"
    if c.indicator == "TRAILING_STOP":
        return f"Trailing stop {float(c.value):.1%} below the peak"
    right = (_describe_operand(c.value["indicator"], c.value.get("params", {}))
             if isinstance(c.value, dict) else f"{c.value:g}")
    return f"{_describe_operand(c.indicator, c.params)} {_OPERATOR_WORDS.get(c.operator, c.operator)} {right}"


def _describe(entry, exits, entry_logic, exit_logic) -> str:
    lines = []
    if entry:
        lines.append("ENTRY: " + (" AND " if entry_logic == "all" else " OR ").join(map(describe_condition, entry)))
    else:
        lines.append("ENTRY: buy on the first day and hold (no entry rule recognised)")
    signals = [c for c in exits if c.indicator not in POSITION_INDICATORS]
    stops = [c for c in exits if c.indicator in POSITION_INDICATORS]
    if signals:
        lines.append("EXIT: " + (" AND " if exit_logic == "all" else " OR ").join(map(describe_condition, signals)))
    lines += [f"EXIT: {describe_condition(c)}" for c in stops]
    if not exits:
        lines.append("EXIT: none (held to the end of the period)")
    return "\n".join(lines)


def _check_operand(name: Any, params: Any) -> tuple[str, dict]:
    name = str(name).upper()
    if name not in SUPPORTED_INDICATORS:
        raise ValueError(f"unknown indicator {name}")
    clean = {}
    for key, val in (params or {}).items():
        number = float(val)
        if not 0 < number <= 1000:
            raise ValueError(f"{name} parameter {key}={val} is out of range")
        clean[key] = int(number) if number.is_integer() else number
    return name, clean


def _to_condition(raw: dict) -> TradeCondition:
    """Validate one parsed condition; raises ValueError/KeyError/TypeError if unusable."""
    operator = raw["operator"]
    if operator not in OPERATORS:
        raise ValueError(f"unknown operator {operator}")
    name = str(raw["indicator"]).upper()
    value = raw["value"]
    if name in POSITION_INDICATORS:
        return TradeCondition(indicator=name, operator=operator, value=float(value))
    name, params = _check_operand(name, raw.get("params"))
    if isinstance(value, dict):
        rhs_name, rhs_params = _check_operand(value["indicator"], value.get("params"))
        value = {"indicator": rhs_name, "params": rhs_params}
    else:
        value = float(value)
    return TradeCondition(indicator=name, params=params, operator=operator, value=value)


def _ask_llm(prompt: str, groq_api_key: str | None) -> dict | None:
    raw = complete(_PROMPT, prompt, max_tokens=1024, temperature=0.0, groq_api_key=groq_api_key)
    if not raw:
        return None
    try:
        parsed = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        for key in ("entry_conditions", "exit_conditions"):
            if not isinstance(parsed.get(key, []), list):
                raise ValueError(f"{key} is not a list")
        return parsed
    except ValueError as e:
        log.warning(f"[Parser] Unusable LLM reply ({e}); using the rule-based parser")
        return None


class StrategyParser:
    def parse(
        self,
        prompt: str,
        asset: str = "SPY",
        start_date: str = "2019-01-01",
        end_date: str = "2024-12-31",
        initial_capital: float = 100_000.0,
        commission_pct: float = 0.001,
        slippage_pct: float = 0.0005,
        max_position_pct: float = 1.0,
        monte_carlo_paths: int = 1000,
        data_provider: str = "angelone",
        locked_fields: frozenset[str] | set[str] = frozenset(),
        groq_api_key: str | None = None,
    ) -> StrategySpec:
        """
        `locked_fields` names the settings (asset, start_date, ...) that the
        caller set explicitly and that the prompt therefore must not override.
        """
        reject_unsupported(prompt)
        found, rule_text = extract_settings(prompt)

        parsed = _ask_llm(prompt, groq_api_key) if llm_available(groq_api_key) else None
        if parsed is None:
            parsed = parse_rules(rule_text)
        elif (llm_asset := str(parsed.get("asset") or "").upper()) and re.match(ASSET_PATTERN, llm_asset):
            found["asset"] = llm_asset      # understands company names, not just tickers

        warnings = [str(w) for w in parsed.get("warnings") or []]
        conditions: dict[str, list[TradeCondition]] = {"entry_conditions": [], "exit_conditions": []}
        for key, bucket in conditions.items():
            for raw in parsed.get(key) or []:
                try:
                    bucket.append(_to_condition(raw))
                except (ValueError, KeyError, TypeError, AttributeError) as e:
                    warnings.append(f"Skipped an unusable {key[:5].strip('_')} rule: {e}")
        entry = [c for c in conditions["entry_conditions"] if c.indicator not in POSITION_INDICATORS]
        exits = conditions["exit_conditions"]
        if not entry:
            warnings.append("No entry rule was recognised, so the strategy buys on the first day and holds.")

        if "start_date" in found:
            try:
                if parse_date(found["start_date"]) >= parse_date(found["end_date"]):
                    raise ValueError
            except ValueError:
                warnings.append(f"Ignored the date range {found.pop('start_date')} to {found.pop('end_date')}.")

        if not 1_000 <= found.get("initial_capital", 1_000) <= 1e9:
            warnings.append(f"Ignored a capital of {found.pop('initial_capital'):,.0f} (allowed: 1,000 to 1 billion).")

        settings = {
            "asset": asset, "start_date": start_date, "end_date": end_date,
            "initial_capital": initial_capital,
            "commission_bps": commission_pct * 10_000, "slippage_bps": slippage_pct * 10_000,
        }
        applied = {k: v for k, v in found.items() if k not in locked_fields}
        settings.update(applied)

        entry_logic = "any" if parsed.get("entry_logic") == "any" else "all"
        exit_logic = "all" if parsed.get("exit_logic") == "all" else "any"
        try:
            strategy_type = StrategyType(parsed.get("strategy_type") or classify_expert(prompt))
        except ValueError:
            strategy_type = StrategyType.ALPHA_SIGNAL
        try:
            confidence = min(max(float(parsed.get("confidence", 0.7)), 0.0), 1.0)
        except (TypeError, ValueError):
            confidence = 0.7

        spec = StrategySpec(
            raw_prompt=prompt,
            asset=settings["asset"],
            start_date=settings["start_date"],
            end_date=settings["end_date"],
            initial_capital=settings["initial_capital"],
            commission_pct=settings["commission_bps"] / 10_000,
            slippage_pct=settings["slippage_bps"] / 10_000,
            max_position_pct=max_position_pct,
            monte_carlo_paths=monte_carlo_paths,
            entry_conditions=entry,
            exit_conditions=exits,
            entry_logic=entry_logic,
            exit_logic=exit_logic,
            strategy_type=strategy_type,
            confidence=confidence,
            parsed_rules_text=_describe(entry, exits, entry_logic, exit_logic),
            warnings=warnings,
            extracted_fields=sorted(applied),
            data_provider=data_provider,
        )
        log.info(f"[Parser] {spec.parsed_rules_text!r} confidence={spec.confidence:.2f}")
        return spec
