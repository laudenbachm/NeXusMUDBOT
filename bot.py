#!/usr/bin/env python3
"""
MUDBot - Main Entry Point
Standalone bot for MajorMUD, HellaMUD, and compatible BBS games.

Connects to a BBS via Telnet, navigates the login sequence, enters
the game, and responds to in-game telepath commands. Logs everything
to a local SQLite database (mudbot.db) — no database server required.

Usage:
    python bot.py                    # Run with live TUI (default)
    python bot.py --headless         # Run without TUI (log file + stdout)
    python bot.py --config mybot.cfg # Use a different config file

Version: 2026.03.29 3:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import argparse
import asyncio
import logging
import sys
from configparser import RawConfigParser as ConfigParser

from core.database import Database
from core.connection import BotConnection


# =============================================================================
# Configuration
# =============================================================================

def load_config(path: str = 'config.cfg') -> ConfigParser:
    """
    Load the bot configuration from an INI-style .cfg file.
    Exits with a clear error if the file cannot be read.
    """
    config = ConfigParser()
    read   = config.read(path)

    if not read:
        print(f"ERROR: Config file not found or unreadable: {path}")
        sys.exit(1)

    return config


# =============================================================================
# Logging Setup
# =============================================================================

def setup_logging(config: ConfigParser):
    """
    Configure logging to write to both mudbot.log and stdout.
    Log level is set in config.cfg [bot] log_level.
    Use DEBUG to see every line sent and received — helpful during initial setup.
    """
    log_level    = config.get('bot', 'log_level', fallback='INFO').upper()
    numeric_level = getattr(logging, log_level, logging.INFO)

    logging.basicConfig(
        level    = numeric_level,
        format   = '%(asctime)s [%(name)s] %(levelname)s: %(message)s',
        handlers = [
            logging.FileHandler('mudbot.log', encoding='utf-8'),
            logging.StreamHandler(sys.stdout),
        ]
    )


# =============================================================================
# Run Modes
# =============================================================================

async def run_headless(config: ConfigParser):
    """
    Run the bot without a TUI. Output is written to mudbot.log and stdout
    as plain text (ANSI codes stripped). Good for running as a background
    service or when a full terminal isn't available.

    If web_terminal is enabled in config.cfg [bot], also writes raw ANSI
    output to webterm.log so the web terminal at /mudbot/ can display it.
    Set web_terminal = false to skip this (e.g. no web server available).
    """
    from core.parser import strip_ansi

    db  = Database(config)
    await db.connect()

    bot = BotConnection(config, db)

    web_terminal = config.getboolean('bot', 'web_terminal', fallback=True)

    if web_terminal:
        webterm = open('webterm.log', 'a', encoding='utf-8', errors='replace')

        async def print_output(raw_line: str):
            """Print plain-text output to stdout and raw ANSI to webterm.log."""
            print(strip_ansi(raw_line), end='', flush=True)
            webterm.write(raw_line if raw_line.endswith('\n') else raw_line + '\n')
            webterm.flush()
    else:
        webterm = None

        async def print_output(raw_line: str):
            """Print plain-text output to stdout only (web terminal disabled)."""
            print(strip_ansi(raw_line), end='', flush=True)

    bot.output_callback = print_output

    try:
        await bot.run()
    finally:
        if webterm:
            webterm.close()
        await db.disconnect()


async def run_tui(config: ConfigParser):
    """
    Run the bot with the Textual TUI. Game output is displayed with full
    ANSI colors in a scrollable panel. Press Ctrl+C to quit cleanly.
    """
    from ui.tui import MudBotApp

    db  = Database(config)
    await db.connect()

    bot = BotConnection(config, db)
    app = MudBotApp(config, bot)

    try:
        await app.run_async()
    finally:
        bot.stop()
        await db.disconnect()


# =============================================================================
# Entry Point
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description = 'MUDBot — BBS bot for MajorMUD, HellaMUD, and compatible games.'
    )
    parser.add_argument(
        '--headless',
        action  = 'store_true',
        help    = 'Run without TUI (plain text output to log and stdout)'
    )
    parser.add_argument(
        '--config',
        default = 'config.cfg',
        help    = 'Path to config file (default: config.cfg)'
    )
    args = parser.parse_args()

    config = load_config(args.config)
    setup_logging(config)

    log = logging.getLogger('mudbot')
    log.info("=" * 60)
    log.info("MUDBot starting up.")
    log.info("Created with Love <3 by Mark Laudenbach in Iowa USA!")
    log.info("=" * 60)

    if args.headless:
        asyncio.run(run_headless(config))
    else:
        asyncio.run(run_tui(config))


if __name__ == '__main__':
    main()
