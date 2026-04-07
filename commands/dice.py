"""
NeXusMUDBOT - Dice Roll Command
Handles the dice roll command that gossips results to all players.

Commands handled here:
  @rolldice - Roll two dice and gossip the result to the game

Version: 2026.04.06 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
import random
from commands.registry import command

logger = logging.getLogger('mudbot.commands.dice')


@command("@rolldice")
async def cmd_rolldice(bot, player: str, args: str):
    """
    Roll two six-sided dice and gossip the result so all players can see it.
    Format: goss <player> has rolled a X and a Y for a combined total of: Z
    """
    die1  = random.randint(1, 6)
    die2  = random.randint(1, 6)
    total = die1 + die2

    await bot.send(f"goss {player} has rolled a {die1} and a {die2} for a combined total of: {total}\r")
    logger.info(f"Dice roll for {player}: {die1} + {die2} = {total}")
