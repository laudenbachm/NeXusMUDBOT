"""
NeXusMUDBOT - Setup Wizard
Interactive first-run configuration builder. Walks through every setting
in config.cfg with prompts and defaults. Writes a finished config.cfg on
completion. Safe to re-run at any time to update your configuration.

Usage:
    python setup.py            # Run the full setup wizard
    python setup.py --skip     # Skip setup (exit immediately, nothing written)

Version: 2026.03.30 12:30A
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import argparse
import os
import socket
import sys
from configparser import RawConfigParser as ConfigParser

# Frozen-aware base directory — works whether run as a script or compiled exe
if getattr(sys, 'frozen', False):
    _BASE_DIR = os.path.dirname(sys.executable)
else:
    _BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(_BASE_DIR, 'config.cfg')

# =============================================================================
# Helpers
# =============================================================================

def ask(prompt: str, default: str = '') -> str:
    """
    Prompt the user for input, showing the default value in brackets.
    Returns the default if the user just presses Enter.
    Raises KeyboardInterrupt (caught at top level) if the user presses Ctrl+C.
    """
    display_default = default if default != '' else '(none)'
    try:
        value = input(f"  {prompt} [{display_default}]: ").strip()
    except EOFError:
        return default
    return value if value != '' else default


def ask_bool(prompt: str, default: bool = True) -> bool:
    """
    Prompt for a yes/no answer. Returns the default on Enter.
    Accepts: y, yes, n, no (case insensitive).
    """
    display_default = 'yes' if default else 'no'
    while True:
        raw = ask(prompt, display_default).lower()
        if raw in ('y', 'yes'):
            return True
        if raw in ('n', 'no'):
            return False
        print("    Please enter yes or no.")


def section(title: str):
    """Print a clearly visible section header."""
    print()
    print(f"  {'─' * 60}")
    print(f"  {title}")
    print(f"  {'─' * 60}")


def test_bbs_connection(host: str, port: int) -> bool:
    """
    Attempt a raw TCP connect to host:port to verify the BBS is reachable.
    Returns True on success, False on failure.
    """
    print(f"\n  Testing connection to {host}:{port} ...", end=' ', flush=True)
    try:
        sock = socket.create_connection((host, port), timeout=5)
        sock.close()
        print("OK!")
        return True
    except (OSError, socket.timeout) as e:
        print(f"FAILED ({e})")
        return False


def load_existing() -> ConfigParser:
    """Load existing config.cfg values so we can pre-fill prompts."""
    cfg = ConfigParser()
    cfg.read(CONFIG_FILE)
    return cfg


def get(cfg: ConfigParser, section: str, key: str, fallback: str = '') -> str:
    """Safely read a value from the loaded config, returning fallback if missing."""
    return cfg.get(section, key, fallback=fallback)


# =============================================================================
# Setup Sections
# =============================================================================

def setup_bbs(cfg: ConfigParser, out: ConfigParser):
    """Collect BBS connection and bot account settings."""
    section("BBS Connection Settings")
    print("  Enter the address and login credentials for your BBS bot account.")
    print()

    host         = ask("BBS hostname or IP",   get(cfg, 'bbs', 'host', 'your-bbs.example.com'))
    port         = ask("BBS port",             get(cfg, 'bbs', 'port', '23'))
    bot_username = ask("Bot BBS login name",   get(cfg, 'bbs', 'bot_username'))
    bot_password = ask("Bot BBS password",     get(cfg, 'bbs', 'bot_password'))

    print()
    print("  The bot's in-game character name may differ from the BBS login.")
    print("  This is the name shown in gossip, e.g. 'Bot gossips: ...'")
    bot_char_name = ask("Bot in-game character name", get(cfg, 'bbs', 'bot_char_name', 'Bot'))

    out.set('bbs', 'host',          host)
    out.set('bbs', 'port',          port)
    out.set('bbs', 'encoding',      get(cfg, 'bbs', 'encoding', 'cp437'))
    out.set('bbs', 'bot_username',  bot_username)
    out.set('bbs', 'bot_password',  bot_password)
    out.set('bbs', 'bot_char_name', bot_char_name)

    return host, int(port)


def setup_game(cfg: ConfigParser, out: ConfigParser):
    """Collect game/module settings."""
    section("Game Settings")
    print("  The game name must match what your BBS displays in menus.")
    print("  Example: HellaMUD, MajorMUD, NexusMUD")
    print()

    name          = ask("Game name (as shown in BBS menus)", get(cfg, 'game', 'name', 'MajorMUD'))
    enter_command = ask("Command to enter the game",         get(cfg, 'game', 'enter_command', 'E'))

    out.set('game', 'name',          name)
    out.set('game', 'enter_command', enter_command)


def setup_login_sequence(cfg: ConfigParser, out: ConfigParser):
    """Collect the BBS login step sequence."""
    section("Login Sequence")
    print("  Each login step waits for a prompt from the BBS then sends a response.")
    print("  Format: prompt text | response to send")
    print("  Available placeholders: {username} {password} {game_name} {enter_command}")
    print()
    print("  The defaults below work for a standard Major BBS / Worldgroup system.")
    print("  Press Enter to accept each default, or type a new value.")
    print()

    # Build defaults — use existing config steps if present, else standard MajorBBS flow
    defaults = [
        get(cfg, 'login_sequence', 'step_1', 'Please Enter your User-ID|{username}'),
        get(cfg, 'login_sequence', 'step_2', 'Enter your PASSWORD|{password}'),
        get(cfg, 'login_sequence', 'step_3', 'for help, or X to Exit|/go {game_name}'),
        get(cfg, 'login_sequence', 'step_4', '[{game_name}]|{enter_command}'),
    ]

    steps = []
    for i, default in enumerate(defaults, 1):
        val = ask(f"Step {i} (prompt|response)", default)
        if val:
            steps.append((f'step_{i}', val))

    # Ask if they want to add more steps
    next_step = len(steps) + 1
    while True:
        print()
        add_more = ask_bool(f"Add another login step (step_{next_step})?", default=False)
        if not add_more:
            break
        val = ask(f"Step {next_step} (prompt|response)", '')
        if val:
            steps.append((f'step_{next_step}', val))
            next_step += 1

    for key, val in steps:
        out.set('login_sequence', key, val)


def setup_always_respond(cfg: ConfigParser, out: ConfigParser):
    """Collect always-respond prompts (e.g. N/Q/C)."""
    section("Always-Respond Prompts")
    print("  These prompts are answered every time they appear — during login,")
    print("  in menus, or in-game. The N/Q/C pager prompt is the most common one.")
    print()

    defaults = [
        get(cfg, 'always_respond', 'prompt_1', '(N)onstop, (Q)uit, or (C)ontinue?|N'),
    ]

    # Collect any additional existing prompts beyond the first
    i = 2
    while True:
        val = get(cfg, 'always_respond', f'prompt_{i}', '')
        if not val:
            break
        defaults.append(val)
        i += 1

    prompts = []
    for i, default in enumerate(defaults, 1):
        val = ask(f"Prompt {i} (prompt|response)", default)
        if val:
            prompts.append((f'prompt_{i}', val))

    # Ask if they want to add more
    next_prompt = len(prompts) + 1
    while True:
        print()
        add_more = ask_bool(f"Add another always-respond prompt (prompt_{next_prompt})?", default=False)
        if not add_more:
            break
        val = ask(f"Prompt {next_prompt} (prompt|response)", '')
        if val:
            prompts.append((f'prompt_{next_prompt}', val))
            next_prompt += 1

    for key, val in prompts:
        out.set('always_respond', key, val)


def setup_bot(cfg: ConfigParser, out: ConfigParser):
    """Collect bot behavior settings."""
    section("Bot Behavior Settings")
    print()

    keepalive = ask("Keepalive interval in seconds",  get(cfg, 'bot', 'keepalive_interval', '120'))
    reconnect = ask("Reconnect delay in seconds",     get(cfg, 'bot', 'reconnect_delay', '30'))
    log_level = ask("Log level (DEBUG/INFO/WARNING)", get(cfg, 'bot', 'log_level', 'INFO'))
    print()
    print("  The embedded web terminal runs on this port. Open your browser to")
    print("  http://localhost:PORT/ to watch the bot live and send commands.")
    web_port  = ask("Web terminal port",              get(cfg, 'bot', 'web_port', '8765'))

    out.set('bot', 'keepalive_interval', keepalive)
    out.set('bot', 'reconnect_delay',    reconnect)
    out.set('bot', 'log_level',          log_level.upper())
    out.set('bot', 'web_port',           web_port)


def setup_discord(cfg: ConfigParser, out: ConfigParser):
    """Collect Discord integration settings."""
    section("Discord Integration")
    print("  All Discord settings are optional — leave blank to disable.")
    print()

    discord_link    = ask("Discord invite link",                        get(cfg, 'bot', 'discord_link', ''))
    webhook         = ask("Discord webhook URL (gossip + auction relay)", get(cfg, 'bot', 'discord_gossip_webhook', ''))
    print()
    print("  The bot can periodically gossip an ad message in-game.")
    print("  Use {discord_link} as a placeholder. Leave blank to disable.")
    gossip_ad       = ask("Gossip ad message",                  get(cfg, 'bot', 'gossip_ad_message', ''))
    gossip_interval = ask("Gossip ad interval in seconds",      get(cfg, 'bot', 'gossip_ad_interval', '21600'))
    print()
    print("  Welcome message sent once via telepath to new players.")
    print("  Placeholders: {username} {game_name} {discord_link}. Leave blank to disable.")
    welcome         = ask("Welcome message",                    get(cfg, 'bot', 'welcome_message', ''))

    out.set('bot', 'discord_link',           discord_link)
    out.set('bot', 'discord_gossip_webhook', webhook)
    out.set('bot', 'gossip_ad_message',      gossip_ad)
    out.set('bot', 'gossip_ad_interval',     gossip_interval)
    out.set('bot', 'welcome_message',        welcome)


# =============================================================================
# Config Writer
# =============================================================================

def write_config(out: ConfigParser):
    """
    Write the finished config to CONFIG_FILE with section comments intact.
    Uses a hand-written template so the output file stays readable and
    matches the style of config.cfg.example.
    """
    bbs  = dict(out['bbs'])
    game = dict(out['game'])
    seq  = dict(out['login_sequence'])
    ar   = dict(out['always_respond'])
    bot  = dict(out['bot'])

    login_steps   = '\n'.join(f'{k} = {v}' for k, v in sorted(seq.items()))
    always_prompts = '\n'.join(f'{k} = {v}' for k, v in sorted(ar.items()))

    content = f"""\
# =============================================================================
# NeXusMUDBOT Configuration File
# Version: 2026.03.30 12:30A
# Created with Love <3 by Mark Laudenbach in Iowa USA!
#
# Edit this file to change bot settings, or run setup.py to use the wizard.
# config.cfg is listed in .gitignore — never commit it (it has passwords).
# =============================================================================


# -----------------------------------------------------------------------------
# BBS Connection Settings
# -----------------------------------------------------------------------------
[bbs]
host          = {bbs['host']}
port          = {bbs['port']}
encoding      = {bbs['encoding']}

# Bot account credentials on the BBS
bot_username  = {bbs['bot_username']}
bot_password  = {bbs['bot_password']}

# The bot's in-game character name as it appears in gossip (e.g. "Bot gossips: ...").
# May differ from bot_username (BBS login). Defaults to bot_username if not set.
bot_char_name = {bbs['bot_char_name']}


# -----------------------------------------------------------------------------
# Game Settings
# -----------------------------------------------------------------------------
[game]
name          = {game['name']}
enter_command = {game['enter_command']}


# -----------------------------------------------------------------------------
# Login Sequence
# Each step waits for a prompt then sends a response: prompt_text|response
# Placeholders: {{username}} {{password}} {{game_name}} {{enter_command}}
# -----------------------------------------------------------------------------
[login_sequence]
{login_steps}


# -----------------------------------------------------------------------------
# Always-Respond Prompts
# Answered every time they appear anywhere in the session: prompt_text|response
# -----------------------------------------------------------------------------
[always_respond]
{always_prompts}


# -----------------------------------------------------------------------------
# Database Settings (SQLite)
# Single .db file, created automatically. No server or credentials needed.
# Uncomment to store in a custom location.
# -----------------------------------------------------------------------------
# [database]
# path = mudbot.db


# -----------------------------------------------------------------------------
# Bot Behavior Settings
# -----------------------------------------------------------------------------
[bot]
# How often to send a keepalive to prevent the BBS from timing us out (seconds)
keepalive_interval = {bot['keepalive_interval']}

# How long to wait before reconnecting after a disconnect (seconds)
reconnect_delay = {bot['reconnect_delay']}

# Log level: DEBUG, INFO, WARNING, ERROR
log_level = {bot['log_level']}

# Port for the embedded web terminal. Open http://localhost:PORT/ in any browser
# to watch the bot live and send commands. Change if 8765 conflicts with another service.
web_port = {bot['web_port']}

# Discord server invite link (used by the @discord command)
discord_link = {bot['discord_link']}

# Discord webhook URL for gossip and auction relay (leave blank to disable).
# To create: Discord channel settings -> Integrations -> Webhooks -> New Webhook
discord_gossip_webhook = {bot['discord_gossip_webhook']}

# In-game advertisement gossipped periodically. Use {{discord_link}} as placeholder.
# Leave blank to disable.
gossip_ad_message = {bot['gossip_ad_message']}
gossip_ad_interval = {bot['gossip_ad_interval']}

# Welcome message sent once via telepath to new players when they first enter the realm.
# Placeholders: {{username}} {{game_name}} {{discord_link}}. Leave blank to disable.
welcome_message = {bot['welcome_message']}
"""

    with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
        f.write(content)


# =============================================================================
# Main
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='NeXusMUDBOT Setup Wizard — interactive config builder.'
    )
    parser.add_argument(
        '--skip',
        action='store_true',
        help='Skip setup and exit immediately (nothing is written)'
    )
    args = parser.parse_args()

    if args.skip:
        print("Setup skipped.")
        sys.exit(0)

    # -------------------------------------------------------------------------
    # Banner
    # -------------------------------------------------------------------------
    print()
    print("  ╔══════════════════════════════════════════════════════════╗")
    print("  ║           NeXusMUDBOT  —  Setup Wizard                  ║")
    print("  ╚══════════════════════════════════════════════════════════╝")
    print()
    print("  This wizard will create your config.cfg file.")
    print("  Press Enter to accept the default shown in [brackets].")
    print("  Press Ctrl+C at any time to exit without saving.")

    # -------------------------------------------------------------------------
    # Check for existing config
    # -------------------------------------------------------------------------
    if os.path.exists(CONFIG_FILE):
        print()
        print(f"  An existing {CONFIG_FILE} was found.")
        overwrite = ask_bool("Reconfigure and overwrite it?", default=False)
        if not overwrite:
            print()
            print("  Setup skipped — existing config.cfg unchanged.")
            sys.exit(0)

    # -------------------------------------------------------------------------
    # Load existing values as defaults
    # -------------------------------------------------------------------------
    existing = load_existing()

    # -------------------------------------------------------------------------
    # Build output config
    # -------------------------------------------------------------------------
    out = ConfigParser()
    for sec in ('bbs', 'game', 'login_sequence', 'always_respond', 'bot'):
        out.add_section(sec)

    try:
        host, port = setup_bbs(existing, out)
        setup_game(existing, out)
        setup_login_sequence(existing, out)
        setup_always_respond(existing, out)
        setup_bot(existing, out)
        setup_discord(existing, out)
    except KeyboardInterrupt:
        print()
        print()
        print("  Setup cancelled — nothing was saved.")
        print()
        sys.exit(0)

    # -------------------------------------------------------------------------
    # Test BBS connection
    # -------------------------------------------------------------------------
    print()
    section("Connection Test")
    reachable = test_bbs_connection(host, port)
    if not reachable:
        print()
        print("  Could not reach the BBS. Check your host and port settings.")
        try:
            save_anyway = ask_bool("Save config anyway?", default=True)
        except KeyboardInterrupt:
            save_anyway = False
        if not save_anyway:
            print("  Setup cancelled — nothing was saved.")
            sys.exit(1)

    # -------------------------------------------------------------------------
    # Write config
    # -------------------------------------------------------------------------
    try:
        write_config(out)
    except KeyboardInterrupt:
        print()
        print("  Setup cancelled — nothing was saved.")
        sys.exit(0)

    # -------------------------------------------------------------------------
    # Done
    # -------------------------------------------------------------------------
    print()
    print(f"  {'─' * 60}")
    print(f"  config.cfg written successfully!")
    print(f"  {'─' * 60}")
    print()
    print("  To start the bot:")
    print("    NeXusMUDBOT.exe             (opens browser automatically)")
    print("    NeXusMUDBOT.exe --headless  (headless — open browser manually at http://localhost:8765/)")
    print()


if __name__ == '__main__':
    main()
