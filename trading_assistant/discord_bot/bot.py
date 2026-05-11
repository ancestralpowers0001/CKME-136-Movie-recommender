"""
Discord bot: monitors configured channels and routes trade signals through
the confirmation → execution pipeline.
"""
from __future__ import annotations

import asyncio
import logging

import discord

from config.settings import (
    DISCORD_BOT_TOKEN, DISCORD_MONITOR_CHANNELS, DISCORD_OWNER_ID
)
from signal_parser.parser import parse_signal
from discord_bot.confirmation import request_confirmation
from ibkr.client import IBKRClient

log = logging.getLogger(__name__)

intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True
intents.dm_reactions = True

# Guard against processing the same message twice (e.g. during reconnects)
_processed_ids: set[int] = set()


class TradingBot(discord.Client):
    def __init__(self, ibkr: IBKRClient):
        super().__init__(intents=intents)
        self.ibkr = ibkr

    async def on_ready(self):
        log.info("Logged in as %s (id=%s)", self.user, self.user.id)
        log.info("Monitoring channels: %s", DISCORD_MONITOR_CHANNELS)
        owner = await self.fetch_user(DISCORD_OWNER_ID)
        if owner:
            dm = await owner.create_dm()
            await dm.send(
                f"🤖 **Trading Assistant online.**\n"
                f"Monitoring: {', '.join(f'#{c}' for c in DISCORD_MONITOR_CHANNELS)}\n"
                f"IBKR connected: {'✅' if self.ibkr.is_connected() else '❌ (will retry on trade)'}"
            )

    async def on_message(self, message: discord.Message):
        # Ignore our own messages
        if message.author == self.user:
            return

        # Ignore messages in DMs (bot commands could go here in future)
        if isinstance(message.channel, discord.DMChannel):
            return

        channel_name = message.channel.name.lower()
        if channel_name not in DISCORD_MONITOR_CHANNELS:
            return

        if message.id in _processed_ids:
            return
        _processed_ids.add(message.id)

        content = message.content.strip()
        if not content:
            return

        log.info("[#%s] %s: %s", channel_name, message.author.display_name, content[:120])

        signal = await parse_signal(
            message_text=content,
            channel_name=channel_name,
            author_name=message.author.display_name,
        )

        if signal is None:
            return

        log.info("Signal detected: %s %s (%s)", signal.action, signal.ticker, signal.asset_type)

        confirmed = await request_confirmation(self, signal)
        if not confirmed:
            return

        success, result_msg = self.ibkr.execute_signal(signal)

        owner = await self.fetch_user(DISCORD_OWNER_ID)
        dm = await owner.create_dm()
        icon = "✅" if success else "❌"
        await dm.send(f"{icon} **{signal.ticker}** — {result_msg}")

        if success:
            log.info("Order executed: %s %s", signal.action, signal.ticker)
        else:
            log.error("Order failed: %s", result_msg)


def run_bot(ibkr: IBKRClient):
    bot = TradingBot(ibkr=ibkr)
    bot.run(DISCORD_BOT_TOKEN, log_handler=None)
