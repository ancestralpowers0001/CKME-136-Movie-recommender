"""
Handles sending trade signal confirmations to the owner via DM
and waiting for their ✅ / ❌ reaction.
"""
from __future__ import annotations

import asyncio
import logging

import discord

from config.settings import (
    DISCORD_OWNER_ID, CONFIRM_EMOJI, REJECT_EMOJI, CONFIRM_TIMEOUT_SECONDS
)
from signal_parser.parser import TradeSignal

log = logging.getLogger(__name__)


async def request_confirmation(
    bot: discord.Client,
    signal: TradeSignal,
) -> bool:
    """
    DM the owner with the trade signal summary. Wait for ✅/❌ reaction.
    Returns True if confirmed, False if rejected or timed out.
    """
    owner = await bot.fetch_user(DISCORD_OWNER_ID)
    if owner is None:
        log.error("Could not fetch owner user (ID %s)", DISCORD_OWNER_ID)
        return False

    embed = _build_embed(signal)
    dm = await owner.create_dm()
    msg = await dm.send(
        content="**Trade Signal Detected** — React to confirm or reject:",
        embed=embed,
    )
    await msg.add_reaction(CONFIRM_EMOJI)
    await msg.add_reaction(REJECT_EMOJI)

    def check(reaction: discord.Reaction, user: discord.User) -> bool:
        return (
            user.id == DISCORD_OWNER_ID
            and reaction.message.id == msg.id
            and str(reaction.emoji) in (CONFIRM_EMOJI, REJECT_EMOJI)
        )

    try:
        reaction, _ = await bot.wait_for(
            "reaction_add", timeout=CONFIRM_TIMEOUT_SECONDS, check=check
        )
        confirmed = str(reaction.emoji) == CONFIRM_EMOJI
        status_text = "CONFIRMED — placing order..." if confirmed else "REJECTED — skipping."
        await dm.send(f"{'✅' if confirmed else '❌'} **{status_text}**")
        return confirmed

    except asyncio.TimeoutError:
        await dm.send(f"⏱️ No response within {CONFIRM_TIMEOUT_SECONDS}s — signal skipped.")
        log.info("Confirmation timed out for %s %s", signal.action, signal.ticker)
        return False


def _build_embed(signal: TradeSignal) -> discord.Embed:
    color = discord.Color.green() if signal.action == "buy" else discord.Color.red()
    embed = discord.Embed(
        title=f"{signal.action.upper()} {signal.ticker} ({signal.asset_type.upper()})",
        color=color,
    )

    if signal.is_option() and signal.strike and signal.expiry:
        embed.add_field(name="Strike", value=f"${signal.strike}", inline=True)
        embed.add_field(name="Expiry", value=signal.expiry, inline=True)
        embed.add_field(name="​", value="​", inline=True)

    embed.add_field(
        name="Entry",
        value=f"${signal.entry}" if signal.entry else "MARKET",
        inline=True,
    )
    if signal.stop_loss:
        embed.add_field(name="Stop Loss", value=f"${signal.stop_loss}", inline=True)
    if signal.take_profit:
        embed.add_field(name="Take Profit", value=f"${signal.take_profit}", inline=True)
    if signal.quantity:
        unit = "contracts" if signal.is_option() else "shares"
        embed.add_field(name="Qty", value=f"{signal.quantity} {unit}", inline=True)
    if signal.notes:
        embed.add_field(name="Notes", value=signal.notes, inline=False)

    embed.set_footer(text=f"#{signal.channel} · {signal.author}")

    if signal.original_message:
        truncated = signal.original_message[:300] + ("..." if len(signal.original_message) > 300 else "")
        embed.add_field(name="Original Message", value=f"```{truncated}```", inline=False)

    return embed
