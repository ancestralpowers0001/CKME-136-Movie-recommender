"""
Parse free-form Discord trade signals into structured TradeSignal objects using Claude.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Literal

import anthropic

from config.settings import ANTHROPIC_API_KEY

log = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

AssetType = Literal["stock", "etf", "call", "put"]
Action = Literal["buy", "sell"]
Channel = Literal["swings", "member_trades", "day_trade", "general"]

_SYSTEM_PROMPT = """You are a financial signal extraction engine for a personal trading assistant.

Your job: read a Discord message from a trading group and determine if it contains a **actionable trade signal**.

A trade signal must have at minimum:
- A clear ticker symbol (e.g. AAPL, SPY, QQQ)
- A clear directional action (buy/long OR sell/short)

If the message is general commentary, news, emojis only, or missing those two elements, output null.

When a valid signal exists, extract these fields into JSON:

{
  "ticker": "AAPL",             // uppercase ticker symbol
  "action": "buy",              // "buy" or "sell"
  "asset_type": "call",        // "stock", "etf", "call", or "put"
  "strike": 200.0,             // option strike price, null for stocks/etfs
  "expiry": "2025-01-17",      // option expiry as YYYY-MM-DD, null for stocks/etfs
  "entry": 3.50,               // limit entry price per share/contract, null = market order
  "stop_loss": 2.50,           // stop loss price, null if not mentioned
  "take_profit": 6.00,         // take profit / target price, null if not mentioned
  "quantity": null,            // number of shares or contracts, null = use default
  "notes": "Swing trade, hold overnight"  // any other relevant context
}

Rules:
- For options: asset_type is "call" or "put", include strike and expiry
- Expiry shorthand: "1/17" or "Jan 17" → determine the nearest future year
- If no expiry year is given, assume the nearest upcoming date from today (2025 or 2026 depending on month)
- Prices like "$3.50", "3.5", "@ 3.50" are all entry prices
- "SL", "stop", "stop loss" → stop_loss
- "TP", "target", "PT" → take_profit
- If the message says "sell to close" on an existing position, action is "sell"
- Output ONLY valid JSON (the object above) or the single word: null
"""


@dataclass
class TradeSignal:
    ticker: str
    action: Action
    asset_type: AssetType
    channel: str
    author: str
    original_message: str
    strike: float | None = None
    expiry: str | None = None
    entry: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    quantity: int | None = None
    notes: str = ""

    def is_option(self) -> bool:
        return self.asset_type in ("call", "put")

    def summary(self) -> str:
        lines = [
            f"**{self.action.upper()} {self.ticker}** ({self.asset_type.upper()})",
        ]
        if self.is_option() and self.strike and self.expiry:
            lines.append(f"Strike: **${self.strike}**  |  Expiry: **{self.expiry}**")
        if self.entry:
            lines.append(f"Entry: **${self.entry}**")
        else:
            lines.append("Entry: **MARKET**")
        if self.stop_loss:
            lines.append(f"Stop Loss: **${self.stop_loss}**")
        if self.take_profit:
            lines.append(f"Take Profit: **${self.take_profit}**")
        if self.quantity:
            unit = "contracts" if self.is_option() else "shares"
            lines.append(f"Qty: **{self.quantity} {unit}**")
        if self.notes:
            lines.append(f"Notes: _{self.notes}_")
        lines.append(f"\nChannel: #{self.channel}  |  From: {self.author}")
        return "\n".join(lines)


async def parse_signal(
    message_text: str,
    channel_name: str,
    author_name: str,
) -> TradeSignal | None:
    """Return a TradeSignal if the message contains an actionable trade, else None."""
    try:
        response = _client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": message_text}],
        )
        raw = response.content[0].text.strip()
    except Exception as exc:
        log.error("Claude API error: %s", exc)
        return None

    if raw.lower() == "null" or not raw.startswith("{"):
        return None

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        log.warning("Could not parse Claude response as JSON: %s", raw)
        return None

    ticker = data.get("ticker", "").upper().strip()
    action = data.get("action", "").lower()
    asset_type = data.get("asset_type", "stock").lower()

    if not ticker or action not in ("buy", "sell"):
        return None
    if asset_type not in ("stock", "etf", "call", "put"):
        asset_type = "stock"

    return TradeSignal(
        ticker=ticker,
        action=action,  # type: ignore[arg-type]
        asset_type=asset_type,  # type: ignore[arg-type]
        channel=channel_name,
        author=author_name,
        original_message=message_text,
        strike=_float(data.get("strike")),
        expiry=data.get("expiry"),
        entry=_float(data.get("entry")),
        stop_loss=_float(data.get("stop_loss")),
        take_profit=_float(data.get("take_profit")),
        quantity=_int(data.get("quantity")),
        notes=data.get("notes", ""),
    )


def _float(v) -> float | None:
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _int(v) -> int | None:
    try:
        return int(v) if v is not None else None
    except (TypeError, ValueError):
        return None
