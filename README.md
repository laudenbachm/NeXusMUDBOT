# NeXusMUDBOT

A standalone bot for **MajorMUD**, **HellaMUD**, and other games running on The Major BBS / Worldgroup platforms. Connects to your BBS via Telnet, logs in automatically, stays in-game, and responds to player commands sent via in-game telepaths.

No Python install required. No database server required. Runs on Windows, Mac, or Linux.

**Created with Love <3 by Mark Laudenbach in Iowa USA!**

---

## Features

- **Telnet connection** to any Major BBS / Worldgroup server with full ANSI color support
- **Configurable login sequence** — no code changes needed for different BBS systems
- **In-game telepath command handling** — players telepath `@commands` to the bot
- **Gossip logging** — all public gossip messages logged to the database
- **Auction logging** — all public auction messages logged to the database
- **Discord relay** — gossip and auction messages forwarded to a Discord channel via webhook
- **SQLite logging** — sessions, players, commands, telepaths, gossips, auctions (single file, zero setup)
- **Auto-reconnect** on disconnect with configurable delay
- **Keepalive pings** to prevent BBS session timeout
- **Periodic in-game gossip ad** — configurable message posted on a schedule
- **First-time player welcome** — sends a telepath to new players when they enter the realm
- **Embedded web terminal** — live ANSI browser terminal, no local client needed
- **Headless mode** — web terminal still available, no browser auto-open (great for servers)
- **Orphaned session cleanup** — hard-killed sessions are closed cleanly on next startup
- **Extensible command system** — add new commands by dropping a file in `commands/`

---

## Getting Started

### Option A — Pre-built Executable (recommended)

1. Download and extract `NeXusMUDBOT.zip`
2. Run **`NeXusMUDBOT-setup.exe`** to create your `config.cfg`
3. Run **`NeXusMUDBOT.exe`** — the bot starts and your browser opens automatically

That's it. No Python, no database server, nothing else to install.

### Option B — Run from Source

```bash
git clone https://github.com/laudenbachm/NeXusMUDBOT.git
cd MUDBOT
pip install -r requirements.txt
python setup.py          # First-time config wizard
python bot.py            # Normal mode (browser opens automatically)
python bot.py --headless # Headless mode (URL printed to console)
```

---

## Running Modes

| Mode | Command | Browser |
|------|---------|---------|
| Normal | `NeXusMUDBOT.exe` | Opens automatically |
| Headless | `NeXusMUDBOT.exe --headless` | Open manually at `http://localhost:8765/` |

In both modes the web terminal is available. Connect any browser to watch the bot live and send commands.

---

## Web Terminal

The embedded web terminal streams live BBS output — full ANSI color, scrollback, command input.

- **Normal mode:** opens automatically in your default browser
- **Headless mode:** connect from any browser to `http://localhost:PORT/`
- Multiple browser tabs can connect at once — all see the same feed
- Commands typed in the input bar are forwarded directly to the BBS
- Port is set in `config.cfg` → `[bot]` → `web_port` (default `8765`)

---

## Configuration

All settings live in `config.cfg`. The setup wizard (`NeXusMUDBOT-setup.exe`) creates this for you.

### `[bbs]` — Connection Settings

| Key | Description |
|-----|-------------|
| `host` | BBS hostname or IP address |
| `port` | Telnet port (usually `23`) |
| `encoding` | Character encoding (usually `cp437` for BBS systems) |
| `terminal_type` | Terminal type reported during negotiation (use `ansi` for ANSI color) |
| `bot_username` | Username the bot logs in with |
| `bot_password` | Password for that account |
| `bot_char_name` | In-game character name as shown in gossip (may differ from login name) |

### `[game]` — Game Settings

| Key | Description |
|-----|-------------|
| `name` | Game name as it appears in BBS menus (e.g. `HELLAMUD`) |
| `enter_command` | Command to enter the game from the main menu (usually `E`) |

### `[login_sequence]` — Login Steps

Define each step of the BBS login flow as `step_N = prompt_text|response`. Steps are matched in order — when the bot sees `prompt_text` it sends `response` and advances.

Available placeholders: `{username}`, `{password}`, `{game_name}`, `{enter_command}`

```ini
[login_sequence]
step_1 = Please Enter your User-ID|{username}
step_2 = Enter your PASSWORD|{password}
step_3 = for help, or X to Exit|/go {game_name}
step_4 = [{game_name}]|{enter_command}
```

### `[always_respond]` — Persistent Prompts

These prompts are answered every time they appear anywhere in the session — perfect for `(N)onstop, (Q)uit, or (C)ontinue?` which can appear repeatedly.

```ini
[always_respond]
prompt_1 = (N)onstop, (Q)uit, or (C)ontinue?|N
```

### `[bot]` — Bot Behavior

| Key | Default | Description |
|-----|---------|-------------|
| `keepalive_interval` | `120` | Seconds between keepalive pings |
| `reconnect_delay` | `30` | Seconds to wait before reconnecting after disconnect |
| `log_level` | `INFO` | Log verbosity: `DEBUG`, `INFO`, `WARNING`, `ERROR` |
| `web_port` | `8765` | Port for the embedded web terminal |
| `discord_link` | | Discord invite URL sent by the `@discord` command |
| `discord_gossip_webhook` | | Discord webhook URL for gossip/auction relay (leave blank to disable) |
| `gossip_ad_message` | | Message to gossip periodically in-game (leave blank to disable) |
| `gossip_ad_interval` | `21600` | Seconds between gossip ads (default 6 hours) |
| `welcome_message` | | Telepath sent to first-time players (leave blank to disable) |

Placeholders available in `gossip_ad_message` and `welcome_message`:

| Placeholder | Resolves to |
|---|---|
| `{username}` | Player's name (welcome message only, substituted per player) |
| `{discord_link}` | `[bot]` `discord_link` value |
| `{game_name}` | `[game]` `name` value |

---

## Discord Relay

The bot forwards gossip and auction messages to a Discord channel in real time:

> **PlayerName** gossips: Hello world!
> **PlayerName** auctions: WTS Dragon Armor 50k

### Setup

1. In Discord, go to your channel → **Edit Channel** → **Integrations** → **Webhooks** → **New Webhook**
2. Copy the Webhook URL
3. Add it to `config.cfg`:

```ini
[bot]
discord_gossip_webhook = https://discord.com/api/webhooks/your-id/your-token
```

The bot's own gossips (including ad messages) are filtered out automatically — only player messages are relayed.

---

## Commands

Players send commands by telepathying `@command` to the bot in-game.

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

Create a `.py` file in `commands/` and import it in `core/connection.py`:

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

Then in `core/connection.py`, add one import line in the "Load command modules" section:

```python
import commands.mycommands  # noqa: F401 - registers @mycommand
```

---

## Database

SQLite — a single `mudbot.db` file in the same folder as the executable. Created automatically on first run. No server, no credentials, no setup.

| Table | Description |
|-------|-------------|
| `sessions` | Bot connect/disconnect times and reasons |
| `players` | Every player seen — alignment, command count, first/last seen, welcomed flag |
| `commands` | Every bot command received (who, what, when, raw line) |
| `telepaths` | All telepath messages (not just bot commands) |
| `gossips` | All public gossip messages |
| `auctions` | All public auction messages |
| `game_log` | Reserved for future use |

Sessions left open by a hard-kill (window X'd) are automatically closed as `Terminated` on the next startup.

---

## Building from Source

Requires Python 3.10+ and PyInstaller:

```bash
pip install pyinstaller
pyinstaller nexusmudbot.spec --noconfirm
```

Output is in `dist/NeXusMUDBOT/`. Zip that folder for distribution.

---

## File Structure

```
NeXusMUDBOT/
├── bot.py                  # Entry point
├── setup.py                # First-time setup wizard
├── config.cfg              # Your config (not committed — see config.cfg.example)
├── config.cfg.example      # Config template
├── requirements.txt        # Python dependencies
├── nexusmudbot.spec        # PyInstaller build spec
│
├── core/
│   ├── connection.py       # Telnet, reconnect, keepalive, telepath/gossip/auction
│   │                       #   dispatch, Discord relay, ad loop, welcome message
│   ├── login.py            # Configurable login sequence + always-respond engine
│   ├── parser.py           # ANSI + control character stripping
│   └── database.py         # SQLite logging layer (aiosqlite)
│
├── commands/
│   ├── registry.py         # @command decorator and dispatch system
│   ├── alignment.py        # @saint @good @neutral @evil @retrain @lawful @unlawful
│   └── info.py             # @discord @help @stats
│
└── web/
    ├── server.py           # Embedded aiohttp WebSocket server
    └── terminal.html       # xterm.js browser terminal
```

---

## License

MIT License — free to use, modify, and share. See [LICENSE](LICENSE) for details.

---

*Created with Love <3 by Mark Laudenbach in Iowa USA!*
