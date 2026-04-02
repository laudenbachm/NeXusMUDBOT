"""
NeXusMUDBOT - Heal Command
Casts a configurable healing spell on a player who is in the same room as the
bot. The spell command, cooldown, and confirmation message are all defined in
config.cfg under [heal].

Use {player} in spell_command as the placeholder for the target's name:
  Example: cast "heal" {player}
  Example: chant cure {player}

Version: 2026.03.31 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from commands.registry import register_command

logger = logging.getLogger('mudbot.commands.heal')


async def cmd_heal(bot, player: str, args: str):
    """
    Cast a healing spell on the requesting player if they are in the same room.
    Spell command, cooldown, and response message are read from config.cfg [heal].
    """
    # Verify the player is physically in the same room as the bot
    in_room = await bot.check_room_presence(player)
    if not in_room:
        room_name    = bot.config.get('room', 'room_name',    fallback='').strip()
        room_message = bot.config.get('room', 'room_message', fallback='').strip()
        await bot.send(f"/{player} Sorry you need to be in the same room as me for this to work\r")
        if room_name or room_message:
            await bot.send(f"/{player} My current location is: {room_name}. {room_message}\r")
        logger.info(f"Denied @heal to {player} — not in room")
        return

    # Read heal settings from config
    spell_command   = bot.config.get('heal', 'spell_command',   fallback='').strip()
    cooldown_amount = bot.config.getint('heal', 'cooldown_amount', fallback=0)
    cooldown_unit   = bot.config.get('heal', 'cooldown_unit',   fallback='minutes').lower()
    heal_message    = bot.config.get('heal', 'heal_message',
                                     fallback='You have been healed. The bill is in the mail.').strip()

    if not spell_command:
        logger.warning(f"@heal used by {player} but spell_command is not set in config.cfg [heal]")
        return

    # Check cooldown
    allowed, deny_msg = await bot.db.can_receive_heal(player, cooldown_amount, cooldown_unit)
    if not allowed:
        await bot.send(f"/{player} {deny_msg}\r")
        logger.info(f"Denied @heal to {player} — {deny_msg}")
        return

    # Cast the spell and confirm to the player
    game_cmd = spell_command.replace('{player}', player)
    await bot.send(f"{game_cmd}\r")
    await bot.send(f"/{player} {heal_message}\r")
    await bot.db.log_heal_given(player)
    logger.info(f"Healed {player} with: {game_cmd}")


def register(config):
    """
    Register the heal command using the name from config.cfg [heal] command.
    Called from BotConnection.__init__ so the command name is read at startup.
    """
    cmd_name = config.get('heal', 'command', fallback='@heal').strip().lower()
    register_command(cmd_name, cmd_heal)
    logger.debug(f"Heal command registered as: {cmd_name}")
