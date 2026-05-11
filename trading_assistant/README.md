# Discord Trading Assistant

A personal assistant that monitors your Discord trading group, parses trade signals using Claude AI, and executes them through Interactive Brokers — with your confirmation required before any order is placed.

## How It Works

```
Discord channel message
        │
        ▼
Claude AI (signal parser)
  → Is this an actionable trade? Extract ticker, action, asset type,
    strike, expiry, entry, stop loss, take profit.
        │
        ▼
DM to you (✅ / ❌)
  → Shows parsed trade details in a rich embed.
  → You react within 120 seconds.
        │
        ▼
Interactive Brokers (ib_insync)
  → Limit order (if entry price given) or Market order
  → Respects MAX_POSITION_USD and MAX_OPTION_CONTRACTS limits
```

## Supported Signals

- **Stocks & ETFs** (market or limit orders)
- **Options** (calls and puts — requires strike and expiry in the message)
- Monitors any configured channels: Swings, Member Trades, Day Trade Alerts, General chat

## Setup

### 1. Install dependencies

```bash
cd trading_assistant
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` and fill in:

| Variable | Description |
|---|---|
| `DISCORD_BOT_TOKEN` | From [Discord Developer Portal](https://discord.com/developers/applications) |
| `DISCORD_OWNER_ID` | Your Discord user ID (Developer Mode → right-click your name → Copy ID) |
| `DISCORD_MONITOR_CHANNELS` | Comma-separated channel names to watch |
| `ANTHROPIC_API_KEY` | From [console.anthropic.com](https://console.anthropic.com) |
| `IBKR_HOST` | Usually `127.0.0.1` |
| `IBKR_PORT` | `7497` = TWS paper, `7496` = TWS live, `4002` = Gateway paper, `4001` = Gateway live |
| `IBKR_CLIENT_ID` | Any integer (unique if running multiple clients) |
| `MAX_POSITION_USD` | Dollar cap per trade (default: $2,000) |
| `MAX_OPTION_CONTRACTS` | Max contracts per option trade (default: 5) |
| `DEFAULT_STOCK_SHARES` | Default share count when not specified (default: 10) |

### 3. Create a Discord bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications) → New Application
2. Bot tab → Add Bot → copy the token → paste into `.env`
3. OAuth2 → URL Generator → select `bot` scope + `Read Messages`, `Send Messages`, `Add Reactions` permissions
4. Invite the bot to your trading server using the generated URL
5. Enable **Message Content Intent** under Bot → Privileged Gateway Intents

### 4. Enable IBKR API access

In TWS: `Edit → Global Configuration → API → Settings`
- ✅ Enable ActiveX and Socket Clients
- ✅ Allow connections from localhost
- Note the socket port (default 7497 for paper)

### 5. Run

```bash
python main.py
```

The bot will DM you on startup to confirm it's online and show IBKR connection status.

## Example Discord Messages It Can Parse

```
Buy AAPL 200C 1/17 @ 3.50 SL 2.50 TP 6.00
```
```
🔥 Adding SPY here, targeting 485. Stop under 478.
```
```
Took a position in TSLA — 250 puts expiring Friday, avg 4.20. Let's see if it breaks down.
```
```
Long QQQ 100 shares at market, swing trade
```

## Risk Disclaimer

This tool places real orders with real money. Always:
- Test on a **paper trading account** first
- Set conservative `MAX_POSITION_USD` limits
- Monitor the bot's log file (`trading_assistant.log`)
- Never leave it running unattended without reviewing the risk settings
