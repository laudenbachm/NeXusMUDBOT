"""
NeXusMUDBOT - Free Coin Command
Gives the requesting player free in-game currency if they are in the same room
as the bot. Supports one-time, interval, or unlimited giving — all configured
in config.cfg under [givemoney].

The player command name is also configurable (default: @freecoin).

Version: 2026.03.31 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from commands.registry import register_command

logger = logging.getLogger('mudbot.commands.money')


async def cmd_freecoin(bot, player: str, args: str):
    """
    Give free in-game coins to a player who is in the same room as the bot.
    Room presence is verified before the give command is issued. Rate limiting
    is handled per the [givemoney] limit setting in config.cfg.
    """
    # Verify the player is physically in the same room as the bot
    in_room = await bot.check_room_presence(player)
    if not in_room:
        room_name    = bot.config.get('room', 'room_name',    fallback='').strip()
        room_message = bot.config.get('room', 'room_message', fallback='').strip()
        await bot.send(f"/{player} Sorry you need to be in the same room as me for this to work\r")
        if room_name or room_message:
            await bot.send(f"/{player} My current location is: {room_name}. {room_message}\r")
        logger.info(f"Denied free coins to {player} — not in room")
        return

    # Read money settings from config
    limit           = bot.config.get('givemoney', 'limit',           fallback='none').lower()
    amount          = bot.config.get('givemoney', 'amount',          fallback='1')
    currency        = bot.config.get('givemoney', 'currency',        fallback='Runic Coin')
    interval_amount = bot.config.getint('givemoney', 'interval_amount', fallback=24)
    interval_unit   = bot.config.get('givemoney', 'interval_unit',   fallback='hours').lower()

    # Check if the player is allowed to receive money right now
    allowed, deny_msg = await bot.db.can_receive_money(
        player, limit, interval_amount, interval_unit
    )
    if not allowed:
        await bot.send(f"/{player} {deny_msg}\r")
        logger.info(f"Denied free coins to {player} — {deny_msg}")
        return

    # Issue the in-game give command and confirm to the player
    await bot.send(f"give {amount} {currency} to {player}\r")
    await bot.send(f"/{player} You have received {amount} {currency}!\r")
    await bot.db.log_money_given(player)
    logger.info(f"Gave {amount} {currency} to {player}")


def register(config):
    """
    Register the free coin command using the name from config.cfg [givemoney] command.
    Called from BotConnection.__init__ so the command name is read at startup.
    """
    cmd_name = config.get('givemoney', 'command', fallback='@freecoin').strip().lower()
    register_command(cmd_name, cmd_freecoin)
    logger.debug(f"Free coin command registered as: {cmd_name}")
