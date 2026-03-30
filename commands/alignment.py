"""
NeXusMUDBOT - Alignment Commands
Handles player alignment and status changes triggered by in-game telepaths.

Commands handled here:
  @saint    - Set player alignment to Saint
  @good     - Set player alignment to Good
  @neutral  - Set player alignment to Neutral
  @evil N   - Add N evil points to a player (e.g. @evil 50)
  @retrain  - Flag player for stat retraining on next login
  @lawful   - Set player to Lawful status
  @unlawful - Set player to Unlawful status

Version: 2026.03.22 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from commands.registry import command

logger = logging.getLogger('mudbot.commands.alignment')


@command("@saint")
async def cmd_saint(bot, player: str, args: str):
    """Set a player's alignment to Saint via the god command, then confirm to the player."""
    logger.info(f"Setting {player} to saint")
    await bot.send(f"sys god {player} saint\r")
    await bot.send(f"/{player} You have been set to saint.\r")
    await bot.db.log_player_alignment(player, 'saint')


@command("@good")
async def cmd_good(bot, player: str, args: str):
    """Set a player's alignment to Good."""
    logger.info(f"Setting {player} to good")
    await bot.send(f"sys god {player} good\r")
    await bot.send(f"/{player} You have been set to good.\r")
    await bot.db.log_player_alignment(player, 'good')


@command("@neutral")
async def cmd_neutral(bot, player: str, args: str):
    """Set a player's alignment to Neutral."""
    logger.info(f"Setting {player} to neutral")
    await bot.send(f"sys god {player} neutral\r")
    await bot.send(f"/{player} You have been set to neutral.\r")
    await bot.db.log_player_alignment(player, 'neutral')


@command("@evil")
async def cmd_evil(bot, player: str, args: str):
    """
    Add evil points to a player.
    The player sends "@evil 50" and args will contain "50".
    Defaults to 0 if no number is provided.
    """
    points = args.strip()
    if not points:
        await bot.send(f"/{player} Usage: @evil <points> — example: @evil 50\r")
        return
    logger.info(f"Adding {points} evil points to {player}")
    await bot.send(f"sys god {player} add evil {points}\r")
    await bot.send(f"/{player} You have had {points} evil points added.\r")
    await bot.db.log_player_alignment(player, f'evil+{points}')


@command("@retrain")
async def cmd_retrain(bot, player: str, args: str):
    """Flag a player for stat retraining the next time they log in."""
    logger.info(f"Setting {player} for retrain")
    await bot.send(f"sys god {player} retrain\r")
    await bot.send(f"/{player} Done. Next time you login you will retrain.\r")


@command("@lawful")
async def cmd_lawful(bot, player: str, args: str):
    """Set a player's status to Lawful."""
    logger.info(f"Setting {player} to lawful")
    await bot.send(f"sys god {player} lawful\r")
    await bot.send(f"/{player} You have been set to lawful.\r")


@command("@unlawful")
async def cmd_unlawful(bot, player: str, args: str):
    """Set a player's status to Unlawful."""
    logger.info(f"Setting {player} to unlawful")
    await bot.send(f"sys god {player} unlawful\r")
    await bot.send(f"/{player} You have been set to unlawful.\r")
