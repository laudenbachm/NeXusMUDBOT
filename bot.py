#!/usr/bin/env python3
"""
NeXusMUDBOT - Main Entry Point
Standalone bot for MajorMUD, HellaMUD, and compatible BBS games.

Connects to a BBS via Telnet, navigates the login sequence, enters
the game, and responds to in-game telepath commands. Logs everything
to a local SQLite database (mudbot.db) — no database server required.

Both modes start an embedded web terminal on web_port (default 8765).
Normal mode also opens the system browser automatically.
Headless mode prints the URL and waits for a manual connection.

Usage:
    python bot.py                    # Run with web terminal (auto-opens browser)
    python bot.py --headless         # Run headless (web terminal URL printed to console)
    python bot.py --config mybot.cfg # Use a different config file

Version: 2026.03.29 11:30P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import argparse
import asyncio
import logging
import os
import sys
from configparser import RawConfigParser as ConfigParser

from core.database import Database
from core.connection import BotConnection

# Absolute path to the directory where bot.py (or the compiled exe) lives.
# When frozen by PyInstaller, sys.executable is the exe path — we use that so
# config.cfg, logs, and the database always sit next to the executable.
# When running as a normal script, we use __file__ as usual.
if getattr(sys, 'frozen', False):
    BOT_DIR = os.path.dirname(sys.executable)
else:
    BOT_DIR = os.path.dirname(os.path.abspath(__file__))


# =============================================================================
# Configuration
# =============================================================================

def load_config(path: str = None) -> ConfigParser:
    """
    Load the bot configuration from an INI-style .cfg file.
    Defaults to config.cfg in the same directory as bot.py so it is always
    found regardless of the working directory (important on Windows).
    Exits with a clear error if the file cannot be read.
    """
    if path is None:
        path = os.path.join(BOT_DIR, 'config.cfg')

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

    Third-party libraries (aiosqlite, telnetlib3, aiohttp, asyncio) are clamped
    to WARNING regardless of log_level to prevent them flooding the log with their
    own internal DEBUG noise. Only mudbot.* loggers follow the configured level.
    """
    log_level     = config.get('bot', 'log_level', fallback='INFO').upper()
    numeric_level = getattr(logging, log_level, logging.INFO)

    log_path = os.path.join(BOT_DIR, 'mudbot.log')

    # Root logger at WARNING so third-party libs stay quiet
    logging.basicConfig(
        level    = logging.WARNING,
        format   = '%(asctime)s [%(name)s] %(levelname)s: %(message)s',
        handlers = [
            logging.FileHandler(log_path, encoding='utf-8'),
            logging.StreamHandler(sys.stdout),
        ]
    )

    # Our own loggers follow the configured level
    logging.getLogger('mudbot').setLevel(numeric_level)


# =============================================================================
# Run Modes
# =============================================================================

async def run_headless(config: ConfigParser):
    """
    Run the bot headless — no auto-open browser, but the web terminal is still
    available. The URL is printed to the console so the sysop can connect from
    any browser on the network. Good for running as a background service on a
    server where there is no desktop.
    """
    from web.server import WebTerminalServer

    db         = Database(config)
    await db.connect()

    bot        = BotConnection(config, db)
    web_server = WebTerminalServer(config, bot, open_browser=False)

    bot.output_callback = web_server.output_callback

    try:
        await web_server.start()
        await bot.run()
    finally:
        bot.stop()               # Signal bot to stop before tearing down the web server
        await web_server.stop()
        await db.disconnect()


async def run_web(config: ConfigParser):
    """
    Run the bot with an embedded web terminal server.
    Opens the sysop's default browser automatically to show game output.
    Multiple browser tabs can connect at once — all see the same feed.

    Port is set in config.cfg [bot] web_port (default 8765).
    """
    from web.server import WebTerminalServer

    db         = Database(config)
    await db.connect()

    bot        = BotConnection(config, db)
    web_server = WebTerminalServer(config, bot)

    # Point the bot's output at the web server so it broadcasts to browsers
    bot.output_callback = web_server.output_callback

    try:
        await web_server.start()
        await bot.run()
    finally:
        bot.stop()               # Signal bot to stop before tearing down the web server
        await web_server.stop()
        await db.disconnect()


# =============================================================================
# Entry Point
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description = 'NeXusMUDBOT — BBS bot for MajorMUD, HellaMUD, and compatible games.'
    )
    parser.add_argument(
        '--headless',
        action  = 'store_true',
        help    = 'Run headless — web terminal available but browser is not opened automatically'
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
    log.info("NeXusMUDBOT starting up.")
    log.info("Created with Love <3 by Mark Laudenbach in Iowa USA!")
    log.info("=" * 60)

    if args.headless:
        asyncio.run(run_headless(config))
    else:
        asyncio.run(run_web(config))


if __name__ == '__main__':
    main()
