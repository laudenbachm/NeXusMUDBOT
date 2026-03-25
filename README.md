# MUDBot

A standalone bot for **MajorMUD**, **HellaMUD**, and other games running on The Major BBS / Worldgroup platforms. Connects to your BBS via Telnet, logs in automatically, stays in-game, and responds to player commands sent via in-game telepaths.

Designed to replace MegaMUD client-based bots with a clean, always-on server process that runs headlessly, reconnects automatically, and logs everything to MySQL/MariaDB.

**Created with Love <3 by Mark Laudenbach in Iowa USA!**

---

## Features

- **Telnet connection** to any Major BBS / Worldgroup server
- **Configurable login sequence** — no code changes needed for different BBS systems
- **In-game telepath command handling** — players telepath `@commands` to the bot
- **Gossip logging** — all public gossip messages logged to the database
- **Discord gossip relay** — gossip messages forwarded to a Discord channel via webhook
- **MySQL/MariaDB logging** — sessions, players, commands, telepaths, gossips
- **Auto-reconnect** on disconnect with configurable delay
- **Keepalive pings** to prevent BBS session timeout
- **Live TUI mode** — full ANSI/color display using Textual
- **Headless mode** — for running as a background service
- **Extensible plugin system** — add new commands by dropping a file in `commands/`
- **Windows deployment tools** — upload files and control the server from Windows

---

## Requirements

**Server (Linux):**
- Python 3.10 or newer
- MySQL or MariaDB (any recent version)
- `screen` (for background service mode)

**Windows deployment machine (optional):**
- Python 3.10 or newer
- `paramiko` (`pip install paramiko`)

---

## Installation

### 1. Clone the repo

```bash
git clone https://github.com/laudenbachm/MUDBOT.git
cd mudbot
```

### 2. Create a virtual environment and install dependencies

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. Configure the bot

```bash
cp config.cfg.example config.cfg
nano config.cfg
```

Fill in your BBS connection details, login sequence, and database credentials. See [Configuration](#configuration) below for a full reference.

### 4. Set up the database

Create a MySQL/MariaDB database and user for the bot. The bot will create its own tables on first run — you just need an empty database.

```sql
CREATE DATABASE mudbot;
CREATE USER 'mudbot'@'localhost' IDENTIFIED BY 'yourpassword';
GRANT ALL PRIVILEGES ON mudbot.* TO 'mudbot'@'localhost';
FLUSH PRIVILEGES;
```

### 5. Run the bot

```bash
# With live TUI (ANSI colors, scrollable output)
python bot.py

# Headless mode (log file + stdout only — good for servers)
python bot.py --headless

# Use a custom config file
python bot.py --config mybot.cfg
```

---

## Running as a Background Service

The recommended way to run the bot on a Linux server is inside a `screen` session so it persists after you log out.

```bash
# Start in background
screen -dmS mudbot bash -c 'cd /home/youruser/mudbot && venv/bin/python bot.py --headless >> mudbot.log 2>&1'

# Attach to see live output
screen -r mudbot

# Detach without stopping
# Press Ctrl+A, then D

# Stop the bot
screen -S mudbot -X quit
```

### Autostart on reboot

Add this to your crontab (`crontab -e`) to start the bot automatically after a server reboot:

```
@reboot sleep 15 && screen -dmS mudbot bash -c 'cd /home/youruser/mudbot && venv/bin/python bot.py --headless >> mudbot.log 2>&1'
```

The 15-second delay gives the network time to come up before the bot tries to connect.

---

## Configuration

All settings live in `config.cfg`. Copy `config.cfg.example` to get started.

### `[bbs]` — Connection Settings

| Key | Description |
|-----|-------------|
| `host` | BBS hostname or IP address |
| `port` | Telnet port (usually 23) |
| `encoding` | Character encoding (usually `cp437` for BBS systems) |
| `bot_username` | Username the bot logs in with |
| `bot_password` | Password for that account |

### `[game]` — Game Settings

| Key | Description |
|-----|-------------|
| `name` | Game name as it appears in BBS menus (e.g. `HELLAMUD`) |
| `enter_command` | Command to enter the game from the main menu (usually `E`) |

### `[login_sequence]` — Login Steps

Define each step of the BBS login flow as `step_N = prompt_text|response`. Steps are matched in order — when the bot sees `prompt_text` in a line, it sends `response` and advances to the next step.

Available placeholders: `{username}`, `{password}`, `{game_name}`, `{enter_command}`

```ini
[login_sequence]
step_1 = Please Enter your User-ID|{username}
step_2 = Enter your PASSWORD|{password}
step_3 = for help, or X to Exit|/go {game_name}
step_4 = [{game_name}]|{enter_command}
```

Add as many steps as your BBS needs. No code changes required.

### `[always_respond]` — Persistent Prompts

These prompts are answered every time they appear, anywhere in the session. Use this for prompts like `(N)onstop, (Q)uit, or (C)ontinue?` that can pop up multiple times.

```ini
[always_respond]
prompt_1 = (N)onstop, (Q)uit, or (C)ontinue?|N
```

### `[database]` — MySQL/MariaDB

| Key | Description |
|-----|-------------|
| `host` | Database hostname (usually `localhost`) |
| `port` | Database port (usually `3306`) |
| `database` | Database name |
| `username` | Database user |
| `password` | Database password |

### `[bot]` — Bot Behavior

| Key | Default | Description |
|-----|---------|-------------|
| `keepalive_interval` | `120` | Seconds between keepalive pings |
| `reconnect_delay` | `30` | Seconds to wait before reconnecting after disconnect |
| `log_level` | `INFO` | Log verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `discord_link` | | Discord invite URL sent by the `@discord` command |
| `discord_gossip_webhook` | | Discord webhook URL for gossip relay (leave blank to disable) |

---

## Discord Gossip Relay

The bot can forward all in-game gossip messages to a Discord channel in real time. Each message appears as:

> **PlayerName** gossips: Hello world!

### Step 1 — Create a Webhook in Discord

1. Open your Discord server and go to the channel you want gossips posted in
2. Click the **gear icon** (Edit Channel) next to the channel name
3. Go to **Integrations** → **Webhooks** → **New Webhook**
4. Give it a name (e.g. `MUDBot Gossip`) and click **Copy Webhook URL**

### Step 2 — Add the URL to config.cfg

Open your `config.cfg` and add the webhook URL under `[bot]`:

```ini
[bot]
discord_gossip_webhook = https://discord.com/api/webhooks/your-webhook-id/your-webhook-token
```

Leave it blank or remove the line entirely to disable the relay.

### Step 3 — Restart the bot

```bash
screen -S mudbot -X quit
screen -dmS mudbot bash -c 'cd /home/youruser/mudbot && venv/bin/python bot.py --headless >> mudbot.log 2>&1'
```

That's it — gossips will now appear in Discord as soon as they are said in-game.

---

## Commands

Players send commands to the bot by telepathying `@command` in-game.

| Command | What it does |
|---------|--------------|
| `@saint` | Set player alignment to Saint |
| `@good` | Set player alignment to Good |
| `@neutral` | Set player alignment to Neutral |
| `@evil <points>` | Add evil points (e.g. `@evil 50`) |
| `@retrain` | Flag player for stat retraining on next login |
| `@lawful` | Set player to Lawful status |
| `@unlawful` | Set player to Unlawful status |
| `@discord` | Telepath the Discord invite link |
| `@stats` | Telepath player's usage stats from the database |
| `@help` | Telepath the full command list |

Unknown commands receive: `INVALID COMMAND — for a list of commands type @help`

---

## Adding New Commands

The command system uses a decorator-based plugin architecture. To add a new command:

1. Create a new `.py` file in the `commands/` directory (or add to an existing one)
2. Import the `@command` decorator and define your handler:

```python
from commands.registry import command
import logging

logger = logging.getLogger('mudbot.commands.mycommands')

@command("@mycommand")
async def cmd_mycommand(bot, player: str, args: str):
    """Brief description of what this command does."""
    await bot.send(f"/{player} Your response here.\r")
    logger.info(f"Ran @mycommand for {player}")
```

3. Import your module in `core/connection.py` (look for the "Load command modules" section):

```python
import commands.mycommands  # noqa: F401 - registers @mycommand
```

That's it. No other changes needed.

---

## Database Tables

Tables are created automatically on first run.

| Table | Description |
|-------|-------------|
| `sessions` | Bot connect/disconnect times and reasons |
| `players` | Every player seen, with alignment, command count, first/last seen |
| `commands` | Every bot command received (who, what, when, raw line) |
| `telepaths` | All telepath messages (not just bot commands) |
| `gossips` | All public gossip messages from all players |
| `game_log` | Reserved for future use |

---

## Windows Deployment Tools

If you develop on Windows, these scripts let you deploy and control the bot remotely using SSH/SFTP via [paramiko](https://www.paramiko.org/).

### Setup

```bash
pip install paramiko
cp server.cfg.example server.cfg
# Edit server.cfg with your SSH credentials
```

### Scripts

| Script | Description |
|--------|-------------|
| `deploy.py` | Upload all bot files and install dependencies (first deploy) |
| `deploy_files.py` | Upload specific files only: `python deploy_files.py core/connection.py` |
| `start_bot.py` | Kill old bot, upload latest files, restart in screen session |
| `watch_log.py` | Stream the live bot log to your terminal |
| `install_autostart.py` | Install `@reboot` crontab entry for auto-start |
| `server_setup.py` | First-time server setup (create venv, install dependencies) |
| `test_run.py` | Run bot for 60 seconds and capture output (startup verification) |

---

## File Structure

```
mudbot/
├── bot.py                  # Entry point (--headless flag available)
├── config.cfg              # Your config (not committed — see config.cfg.example)
├── config.cfg.example      # Config template — copy this to get started
├── server.cfg              # SSH deployment credentials (not committed)
├── server.cfg.example      # Deployment credentials template
├── requirements.txt        # Python dependencies
├── .gitignore
│
├── core/
│   ├── connection.py       # Async telnet, reconnect, keepalive, command dispatch
│   ├── login.py            # Configurable login sequence engine
│   ├── parser.py           # ANSI + control character stripping
│   └── database.py         # MySQL/MariaDB logging layer
│
├── commands/
│   ├── registry.py         # @command decorator and dispatch system
│   ├── alignment.py        # @saint @good @neutral @evil @retrain @lawful @unlawful
│   └── info.py             # @discord @help @stats
│
├── ui/
│   └── tui.py              # Textual TUI (live ANSI display)
│
└── (Windows deployment tools)
    ├── deploy.py
    ├── deploy_files.py
    ├── start_bot.py
    ├── watch_log.py
    ├── install_autostart.py
    ├── server_setup.py
    └── test_run.py
```

---

## License

MIT License — free to use, modify, and share. See [LICENSE](LICENSE) for details.

---

*Created with Love <3 by Mark Laudenbach in Iowa USA!*
