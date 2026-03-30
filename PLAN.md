# NeXusMUDBOT — Development Plan

Version 2 focused on making NeXusMUDBOT accessible to sysops of all skill levels:
no MySQL, no Python install required, runs on Windows, guided setup wizard.

---

## Phase 1 — SQLite (replace MySQL/MariaDB) ✅ COMPLETE

- Rewrote `core/database.py` to use `aiosqlite` (async SQLite)
- Single `mudbot.db` file in bot directory — zero install, zero config
- Schema: sessions, players, commands, telepaths, gossips, auctions, game_log
- Removed `[database]` MySQL section from config.cfg
- Swapped `aiomysql` → `aiosqlite` in requirements.txt
- Added orphaned session cleanup on startup (handles hard-kill / window X)

---

## Phase 2 — Web Terminal ✅ COMPLETE

- Replaced Textual TUI with embedded aiohttp WebSocket server + xterm.js browser terminal
- Full ANSI color via binary WebSocket frames
- Agave monospace font, auto-scaling with 80-column minimum enforcement (fitTerminal())
- ANSI DSR auto-sensing response (`\x1b[6n` → `\x1b[24;80R`)
- Favicon served from `web/favicon.ico`
- Both normal and headless modes run the web terminal
- Clean shutdown: WebSocket clients closed, background tasks awaited before exit

---

## Phase 3 — Setup Wizard ✅ COMPLETE

- `setup.py` / `NeXusMUDBOT-setup.exe` — interactive config builder
- Asks for `web_port` (replaced old PHP `web_terminal` toggle)
- Live telnet reachability test, Ctrl+C safe, preserves existing config values

---

## Phase 4 — Windows Support ✅ COMPLETE

- asyncio IocpProactor (Windows IOCP) — no event loop policy hacks needed
- PyInstaller frozen exe path handling (`sys.executable`, `sys._MEIPASS`)
- All Linux-specific code removed
- Tested on Windows 11

---

## Phase 5 — PyInstaller Packaging ✅ COMPLETE

- `nexusmudbot.spec` builds two executables:
  - `NeXusMUDBOT.exe` — main bot (normal + headless modes)
  - `NeXusMUDBOT-setup.exe` — first-time setup wizard
- `terminal.html` and `favicon.ico` bundled via `BOT_DATAS`
- Output: `dist/NeXusMUDBOT/` folder (~15MB zipped)

---

## Deferred / Known Issues

- **Cursor position after HP prompt**: `[HP=35]:` — cursor drops to a new line in the
  web terminal instead of sitting inline after the colon (as it does in a real terminal).
  Likely a prompt-flush / line ending issue in `_read_loop` or `output_callback`.
  Deferred by user.

---

## Future Ideas

- Web dashboard (reads SQLite — sessions, players, commands, gossips, auctions)
- Discord → MUD relay (two-way, not just MUD → Discord)
- Permission/deny system per player
- Multi-MUD support — single process manages multiple BBS connections with shared
  command registry and cross-MUD chat relay (HellaMUD + NeXusMUD on PlayPenBBS)
- Plugin marketplace for community commands
- Systemd unit file for clean Linux service deployment
