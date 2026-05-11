"""
Interactive Brokers order execution via ib_insync.
Connects to a locally running TWS or IB Gateway.
"""
from __future__ import annotations

import logging
from datetime import datetime, date

from ib_insync import IB, Contract, LimitOrder, MarketOrder, Stock, Option, Trade

from config.settings import (
    IBKR_HOST, IBKR_PORT, IBKR_CLIENT_ID,
    MAX_POSITION_USD, MAX_OPTION_CONTRACTS, DEFAULT_STOCK_SHARES,
)
from signal_parser.parser import TradeSignal

log = logging.getLogger(__name__)


class IBKRClient:
    def __init__(self):
        self._ib = IB()

    def connect(self) -> bool:
        try:
            self._ib.connect(IBKR_HOST, IBKR_PORT, clientId=IBKR_CLIENT_ID)
            log.info("Connected to IBKR at %s:%s", IBKR_HOST, IBKR_PORT)
            return True
        except Exception as exc:
            log.error("IBKR connection failed: %s", exc)
            return False

    def disconnect(self):
        if self._ib.isConnected():
            self._ib.disconnect()

    def is_connected(self) -> bool:
        return self._ib.isConnected()

    def execute_signal(self, signal: TradeSignal) -> tuple[bool, str]:
        """
        Place the order for the given signal.
        Returns (success, message).
        """
        if not self.is_connected():
            if not self.connect():
                return False, "Could not connect to IBKR. Is TWS/IB Gateway running?"

        try:
            contract = self._build_contract(signal)
            if contract is None:
                return False, "Could not build contract — check strike/expiry for options."

            # Qualify the contract (fills in conId, exchange details)
            qualified = self._ib.qualifyContracts(contract)
            if not qualified:
                return False, f"IBKR could not find contract for {signal.ticker}."
            contract = qualified[0]

            quantity = self._resolve_quantity(signal, contract)
            order = self._build_order(signal, quantity)

            trade: Trade = self._ib.placeOrder(contract, order)
            self._ib.sleep(1)  # brief wait so status updates

            status = trade.orderStatus.status
            order_id = trade.order.orderId
            log.info("Order placed: %s %s — status=%s orderId=%s", signal.action, signal.ticker, status, order_id)

            return True, f"Order placed (ID {order_id}) — status: **{status}**"

        except Exception as exc:
            log.exception("Order placement error")
            return False, f"Error placing order: {exc}"

    def _build_contract(self, signal: TradeSignal) -> Contract | None:
        if signal.is_option():
            if not signal.strike or not signal.expiry:
                return None
            try:
                expiry_fmt = datetime.strptime(signal.expiry, "%Y-%m-%d").strftime("%Y%m%d")
            except ValueError:
                return None
            right = "C" if signal.asset_type == "call" else "P"
            return Option(
                symbol=signal.ticker,
                lastTradeDateOrContractMonth=expiry_fmt,
                strike=signal.strike,
                right=right,
                exchange="SMART",
                currency="USD",
            )
        else:
            return Stock(symbol=signal.ticker, exchange="SMART", currency="USD")

    def _resolve_quantity(self, signal: TradeSignal, contract: Contract) -> int:
        if signal.quantity:
            if signal.is_option():
                return min(signal.quantity, MAX_OPTION_CONTRACTS)
            return signal.quantity

        if signal.is_option():
            # Default to 1 contract unless entry price fits within budget
            if signal.entry:
                max_contracts = int(MAX_POSITION_USD / (signal.entry * 100))
                return max(1, min(max_contracts, MAX_OPTION_CONTRACTS))
            return 1
        else:
            # For stocks: use default share count, capped by dollar limit
            if signal.entry:
                max_shares = int(MAX_POSITION_USD / signal.entry)
                return max(1, min(max_shares, DEFAULT_STOCK_SHARES))
            return DEFAULT_STOCK_SHARES

    def _build_order(self, signal: TradeSignal, quantity: int):
        action = "BUY" if signal.action == "buy" else "SELL"
        if signal.entry:
            return LimitOrder(action=action, totalQuantity=quantity, lmtPrice=signal.entry)
        return MarketOrder(action=action, totalQuantity=quantity)

    def get_account_summary(self) -> dict:
        if not self.is_connected():
            self.connect()
        summary = self._ib.accountSummary()
        return {s.tag: s.value for s in summary}
