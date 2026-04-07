"""
NeXusMUDBOT - Setup Wizard
Interactive first-run configuration builder. Walks through every setting
in config.cfg with prompts and defaults. Writes a finished config.cfg on
completion. Safe to re-run at any time to update your configuration.

Usage:
    python setup.py            # Run the full setup wizard
    python setup.py --skip     # Skip setup (exit immediately, nothing written)

Version: 2026.04.06 12:00P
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


def setup_commands(cfg: ConfigParser, out: ConfigParser, freecoin_key: str, heal_key: str):
    """Ask the sysop which bot commands to enable or disable."""
    section("Command Toggles")
    print("  Enable or disable individual bot commands.")
    print("  Disabled commands are silently ignored when players use them.")
    print()

    # Fixed commands (registered by decorator — key is the command name minus @)
    fixed = [
        ('saint',    'saint'),
        ('good',     'good'),
        ('neutral',  'neutral'),
        ('evil',     'evil'),
        ('retrain',  'retrain'),
        ('lawful',   'lawful'),
        ('unlawful', 'unlawful'),
        ('discord',  'discord'),
        ('help',     'help'),
        ('stats',    'stats'),
        ('rolldice', 'rolldice'),
    ]
    # Config-driven commands — key is derived from the configured command name
    configurable = [
        (freecoin_key, f'{freecoin_key} (free coins)'),
        (heal_key,     f'{heal_key} (heal)'),
    ]

    for key, label in fixed + configurable:
        current = get(cfg, 'commands', key, 'true').lower() in ('true', '1', 'yes')
        enabled = ask_bool(f"Enable @{label}?", default=current)
        out.set('commands', key, 'true' if enabled else 'false')


def setup_room(cfg: ConfigParser, out: ConfigParser):
    """Collect the room location settings used by room-required commands."""
    section("Room Settings")
    print("  Commands like @freecoin and @heal require the player to be in the same")
    print("  room as the bot. If they are not, the bot tells them where to find it.")
    print()

    room_name    = ask("Bot's current room name",
                       get(cfg, 'room', 'room_name', 'Temple, Halls of the Dead'))
    room_message = ask('Navigation hint shown to players (e.g. Type "sys goto sil" to meet me.)',
                       get(cfg, 'room', 'room_message', ''))

    out.set('room', 'room_name',    room_name)
    out.set('room', 'room_message', room_message)


def setup_givemoney(cfg: ConfigParser, out: ConfigParser) -> str:
    """
    Collect free coin command settings.
    Returns the command key (command name minus @) for use in [commands].
    """
    section("Free Coin Command (@freecoin)")
    print("  Gives a player free in-game currency when they are in the same room.")
    print()

    command  = ask("Player command (e.g. @freecoin)",
                   get(cfg, 'givemoney', 'command', '@freecoin'))
    currency = ask("Currency name (e.g. Runic Coin, Plat, Gold)",
                   get(cfg, 'givemoney', 'currency', 'Runic Coin'))
    amount   = ask("Amount to give per request",
                   get(cfg, 'givemoney', 'amount', '1'))

    print()
    print("  Limit: none = unlimited | once = one time ever | interval = once per time window")
    limit = ask("Limit type (none / once / interval)",
                get(cfg, 'givemoney', 'limit', 'interval')).lower()

    interval_amount = get(cfg, 'givemoney', 'interval_amount', '24')
    interval_unit   = get(cfg, 'givemoney', 'interval_unit',   'hours')
    if limit == 'interval':
        print()
        interval_amount = ask("Interval amount (number)",         interval_amount)
        interval_unit   = ask("Interval unit (hours / days)",     interval_unit).lower()

    out.set('givemoney', 'command',         command)
    out.set('givemoney', 'currency',        currency)
    out.set('givemoney', 'amount',          amount)
    out.set('givemoney', 'limit',           limit)
    out.set('givemoney', 'interval_amount', interval_amount)
    out.set('givemoney', 'interval_unit',   interval_unit)

    return command.lstrip('@').lower()


def setup_heal(cfg: ConfigParser, out: ConfigParser) -> str:
    """
    Collect heal command settings.
    Returns the command key (command name minus @) for use in [commands].
    """
    section("Heal Command (@heal)")
    print("  Casts a healing spell on a player who is in the same room as the bot.")
    print("  Use {player} in the spell command as the placeholder for the player's name.")
    print()

    command       = ask("Player command (e.g. @heal)",
                        get(cfg, 'heal', 'command', '@heal'))
    spell_command = ask('In-game spell command (e.g. cast "heal" {player})',
                        get(cfg, 'heal', 'spell_command', 'cast "heal" {player}'))

    print()
    print("  Set cooldown to 0 for no limit (players can request heals any time).")
    cooldown_amount = ask("Cooldown amount (0 = no limit)",
                          get(cfg, 'heal', 'cooldown_amount', '30'))
    cooldown_unit   = ask("Cooldown unit (seconds / minutes / hours / days)",
                          get(cfg, 'heal', 'cooldown_unit', 'minutes')).lower()

    print()
    heal_message = ask("Message sent to player after healing",
                       get(cfg, 'heal', 'heal_message',
                           'You have been healed. The bill is in the mail.'))

    out.set('heal', 'command',         command)
    out.set('heal', 'spell_command',   spell_command)
    out.set('heal', 'cooldown_amount', cooldown_amount)
    out.set('heal', 'cooldown_unit',   cooldown_unit)
    out.set('heal', 'heal_message',    heal_message)

    return command.lstrip('@').lower()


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
    bbs       = dict(out['bbs'])
    game      = dict(out['game'])
    seq       = dict(out['login_sequence'])
    ar        = dict(out['always_respond'])
    bot       = dict(out['bot'])
    cmds      = dict(out['commands'])
    room      = dict(out['room'])
    givemoney = dict(out['givemoney'])
    heal      = dict(out['heal'])

    login_steps    = '\n'.join(f'{k} = {v}' for k, v in sorted(seq.items()))
    always_prompts = '\n'.join(f'{k} = {v}' for k, v in sorted(ar.items()))
    cmd_lines      = '\n'.join(f'{k} = {v}' for k, v in sorted(cmds.items()))

    content = f"""\
# =============================================================================
# NeXusMUDBOT Configuration File
# Version: 2026.03.31 12:00P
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


# -----------------------------------------------------------------------------
# Command Toggles
# Set any command to false to disable it. Disabled commands are silently
# ignored when players use them and are excluded from the @help list.
# All commands default to enabled if not listed here.
# -----------------------------------------------------------------------------
[commands]
{cmd_lines}


# -----------------------------------------------------------------------------
# Room Settings
# Used by commands that require the player to be in the same room as the bot.
# -----------------------------------------------------------------------------
[room]
room_name    = {room['room_name']}
room_message = {room['room_message']}


# -----------------------------------------------------------------------------
# Heal Command Settings
# spell_command: in-game command to run. Use {{player}} as the target placeholder.
#   Examples: cast "heal" {{player}}  |  chant cure {{player}}
# cooldown_amount: 0 = no cooldown (unlimited heals)
# cooldown_unit: seconds | minutes | hours | days
# -----------------------------------------------------------------------------
[heal]
command         = {heal['command']}
spell_command   = {heal['spell_command']}
cooldown_amount = {heal['cooldown_amount']}
cooldown_unit   = {heal['cooldown_unit']}
heal_message    = {heal['heal_message']}


# -----------------------------------------------------------------------------
# Free Coin Command Settings
# currency: name used in the in-game give command (e.g. Runic Coin, Plat, Gold)
# limit: none = unlimited | once = one time ever | interval = once per time window
# interval_amount / interval_unit: used only when limit = interval
# -----------------------------------------------------------------------------
[givemoney]
command          = {givemoney['command']}
currency         = {givemoney['currency']}
amount           = {givemoney['amount']}
limit            = {givemoney['limit']}
interval_amount  = {givemoney['interval_amount']}
interval_unit    = {givemoney['interval_unit']}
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
    print("  ║           NeXusMUDBOT  —  Setup Wizard                   ║")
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
    for sec in ('bbs', 'game', 'login_sequence', 'always_respond', 'bot',
                'commands', 'room', 'givemoney', 'heal'):
        out.add_section(sec)

    try:
        host, port    = setup_bbs(existing, out)
        setup_game(existing, out)
        setup_login_sequence(existing, out)
        setup_always_respond(existing, out)
        setup_bot(existing, out)
        setup_discord(existing, out)
        # Collect configurable command names first so setup_commands can use them
        freecoin_key  = setup_givemoney(existing, out)
        heal_key      = setup_heal(existing, out)
        setup_room(existing, out)
        setup_commands(existing, out, freecoin_key, heal_key)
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
