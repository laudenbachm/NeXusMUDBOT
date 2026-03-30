"""
NeXusMUDBOT - Command Registry
Provides the @command decorator and the dispatch function.

To add a new command:
  1. Create a new .py file in the commands/ directory (or add to an existing one).
  2. Import and use the @command decorator.
  3. Import the module in bot.py (look for the "Load command modules" section).

That's it. No other changes needed.

Version: 2026.03.22 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from typing import Callable, Dict

logger = logging.getLogger('mudbot.commands')

# Global registry: maps command string -> async handler function
# Populated at startup when command modules are imported.
# Example: {"@saint": <coroutine cmd_saint>, "@discord": <coroutine cmd_discord>}
_REGISTRY: Dict[str, Callable] = {}


def command(name: str) -> Callable:
    """
    Decorator that registers an async function as a bot command handler.

    Usage:
        @command("@saint")
        async def cmd_saint(bot, player: str, args: str):
            await bot.send(f"sys god {player} saint\\r")

    Args:
        name: The command string players type after @, including the @ sign.
    """
    def decorator(func: Callable) -> Callable:
        _REGISTRY[name.lower()] = func
        logger.debug(f"Command registered: {name}")
        return func
    return decorator


async def dispatch(bot, command_name: str, player: str, args: str) -> bool:
    """
    Look up a command by name and execute it.

    Args:
        bot:          The BotConnection instance (passed to the handler).
        command_name: The command string, e.g. "@saint".
        player:       Name of the player who sent the command.
        args:         Any text after the command (e.g. "50" in "@evil 50").

    Returns:
        True if the command was found and executed, False if unknown.
    """
    handler = _REGISTRY.get(command_name.lower())

    if handler:
        logger.info(f"Command '{command_name}' from '{player}' args='{args}'")
        await handler(bot, player, args)
        return True

    logger.warning(f"Unknown command '{command_name}' from '{player}'")
    return False


def list_commands() -> list:
    """Return a sorted list of all registered command names."""
    return sorted(_REGISTRY.keys())
