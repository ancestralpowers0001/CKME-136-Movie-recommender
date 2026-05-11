import os
from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return val


DISCORD_BOT_TOKEN = _require("DISCORD_BOT_TOKEN")
DISCORD_OWNER_ID = int(_require("DISCORD_OWNER_ID"))

_raw_channels = os.getenv("DISCORD_MONITOR_CHANNELS", "swings,member-trades,day-trade-alerts,general")
DISCORD_MONITOR_CHANNELS: list[str] = [c.strip().lower() for c in _raw_channels.split(",") if c.strip()]

ANTHROPIC_API_KEY = _require("ANTHROPIC_API_KEY")

IBKR_HOST = os.getenv("IBKR_HOST", "127.0.0.1")
IBKR_PORT = int(os.getenv("IBKR_PORT", "7497"))
IBKR_CLIENT_ID = int(os.getenv("IBKR_CLIENT_ID", "1"))

MAX_POSITION_USD = float(os.getenv("MAX_POSITION_USD", "2000"))
MAX_OPTION_CONTRACTS = int(os.getenv("MAX_OPTION_CONTRACTS", "5"))
DEFAULT_STOCK_SHARES = int(os.getenv("DEFAULT_STOCK_SHARES", "10"))

CONFIRM_EMOJI = "✅"
REJECT_EMOJI = "❌"
CONFIRM_TIMEOUT_SECONDS = 120
