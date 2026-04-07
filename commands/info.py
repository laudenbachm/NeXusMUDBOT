"""
NeXusMUDBOT - Info / Utility Commands
Handles informational commands that send data back to players.

Commands handled here:
  @discord - Send the player the Discord server invite link
  @help    - Send the player a list of available bot commands
  @stats   - Send the player their usage stats from the database

Version: 2026.03.31 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from datetime import datetime
import commands.registry as cmd_registry
from commands.registry import command

logger = logging.getLogger('mudbot.commands.info')


@command("@discord")
async def cmd_discord(bot, player: str, args: str):
    """
    Send the player a telepath with the Discord server invite link.
    The link is configured in config.cfg under [bot] discord_link.
    """
    discord_link = bot.config.get('bot', 'discord_link', fallback='')

    if discord_link:
        await bot.send(f"/{player} Here is the link to our Discord server: {discord_link}\r")
        logger.info(f"Sent Discord link to {player}")
    else:
        logger.warning("@discord command used but discord_link is not set in config.cfg [bot]")


@command("@help")
async def cmd_help(bot, player: str, args: str):
    """
    Send the player a list of all enabled bot commands.
    Splits into multiple telepaths if the list exceeds 140 characters per line.
    """
    enabled = [
        name for name in cmd_registry.list_commands()
        if bot.config.getboolean('commands', name.lstrip('@').lower(), fallback=True)
    ]

    # Build lines that fit within the 140-character telepath limit.
    # First line starts with "Commands: ", continuation lines start with "...".
    lines   = []
    prefix  = f"/{player} Commands: "
    current = prefix

    for cmd in enabled:
        # +1 for the space separator between commands
        candidate = current + (cmd if current == prefix else ' ' + cmd)
        if len(candidate) > 140 and current != prefix:
            # Current line is full — flush it and start a continuation line
            lines.append(current)
            current = f"/{player} ... {cmd}"
        else:
            current = candidate

    # Flush the last line
    if current not in (prefix, ''):
        lines.append(current)

    for line in lines:
        await bot.send(line + "\r")

    logger.info(f"Sent help list to {player} in {len(lines)} telepath(s)")


@command("@stats")
async def cmd_stats(bot, player: str, args: str):
    """
    Send the player their usage stats from the database.
    Shows total commands used, first seen date, and last known alignment.
    """
    stats = await bot.db.get_player_stats(player)

    if stats:
        # SQLite stores dates as ISO strings — parse before formatting
        first_seen  = datetime.fromisoformat(stats['first_seen']).strftime('%Y-%m-%d')
        last_seen   = datetime.fromisoformat(stats['last_seen']).strftime('%Y-%m-%d')
        count       = stats['command_count']
        alignment   = stats['last_alignment'] or 'unknown'
        await bot.send(
            f"/{player} Stats: Commands used: {count} | "
            f"First seen: {first_seen} | Last seen: {last_seen} | "
            f"Alignment: {alignment}\r"
        )
    else:
        await bot.send(f"/{player} No stats on file for you yet.\r")

    logger.info(f"Sent stats to {player}")
