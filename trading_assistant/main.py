#!/usr/bin/env python3
"""
Discord Trading Assistant — entry point.

Usage:
    python main.py

Requirements:
    - Copy .env.example → .env and fill in all values
    - TWS or IB Gateway must be running and API connections enabled
    - pip install -r requirements.txt
"""
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("trading_assistant.log"),
    ],
)
log = logging.getLogger(__name__)


def main():
    # Validate config early so we fail fast with a clear message
    try:
        from config import settings  # noqa: F401
    except RuntimeError as exc:
        log.error("Configuration error: %s", exc)
        log.error("Copy .env.example to .env and fill in the required values.")
        sys.exit(1)

    from ibkr.client import IBKRClient
    from discord_bot.bot import run_bot

    ibkr = IBKRClient()
    connected = ibkr.connect()
    if not connected:
        log.warning(
            "Could not connect to IBKR at startup. "
            "Make sure TWS or IB Gateway is running with API connections enabled. "
            "The bot will attempt to reconnect when a trade is confirmed."
        )

    log.info("Starting Discord bot...")
    run_bot(ibkr)


if __name__ == "__main__":
    main()
