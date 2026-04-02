"""
NeXusMUDBOT - Command Registry
Provides the @command decorator and the dispatch function.

To add a new command:
  1. Create a new .py file in the commands/ directory (or add to an existing one).
  2. Import and use the @command decorator.
  3. Import the module in bot.py (look for the "Load command modules" section).

That's it. No other changes needed.

Version: 2026.03.31 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from typing import Callable, Dict, Optional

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
        # Check if command is enabled in config [commands] section (defaults to enabled)
        cfg_key = command_name.lstrip('@').lower()
        if not bot.config.getboolean('commands', cfg_key, fallback=True):
            logger.info(f"Command '{command_name}' from '{player}' is disabled in config, ignoring")
            return False
        logger.info(f"Command '{command_name}' from '{player}' args='{args}'")
        await handler(bot, player, args)
        return True

    logger.warning(f"Unknown command '{command_name}' from '{player}'")
    return False


def register_command(name: str, func: Callable):
    """Register a command handler without using the decorator (for config-driven command names)."""
    _REGISTRY[name.lower()] = func
    logger.debug(f"Command registered: {name}")


def list_commands() -> list:
    """Return a sorted list of all registered command names."""
    return sorted(_REGISTRY.keys())
