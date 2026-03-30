# MUDBot v2 — Development Plan

Version 2 focuses on making MUDBot accessible to sysops of all skill levels:
no MySQL, no Python install required, runs on Windows, guided setup wizard.

---

## Phase 1 — SQLite (replace MySQL/MariaDB) ✅ IN PROGRESS
**Goal:** Eliminate the database server requirement entirely.

- Replace `core/database.py` with SQLite using Python's built-in `sqlite3` (async via `aiosqlite`)
- Single `.db` file lives in the bot directory — zero install, zero configuration
- Schema stays the same: sessions, players, commands, telepaths, gossips
- Remove `[database]` section from config.cfg — no longer needed
- Swap `aiomysql` → `aiosqlite` in requirements.txt
- Update config.cfg.example

---

## Phase 2 — Web Terminal Toggle
**Goal:** Make the web terminal optional for sysops without a web server.

- Add `web_terminal = true` to `[bot]` in config.cfg (defaults true — backwards compatible)
- Bot skips writing `webterm.log` when disabled
- Setup wizard asks about this with a note that PHP + web server is required

---

## Phase 3 — Setup Wizard
**Goal:** Friendly first-run experience for non-technical sysops.

- `setup.py` — interactive config builder, walks through every setting
- Shows current/default in brackets — press Enter to keep, type to change
- Live telnet reachability test for BBS host:port before saving
- Detects existing config.cfg — offers to reconfigure or skip
- `--skip` flag and Ctrl+C exit cleanly without writing partial config
- Sections: BBS, Game, Login Sequence, Bot Behavior, Discord, Web Terminal

---

## Phase 4 — Windows Support
**Goal:** First-class Windows compatibility.

- Audit and remove all Linux-specific code paths
- Windows autostart via Task Scheduler (replaces crontab)
- Update `install_autostart.py` to detect OS and do the right thing
- Update README with Windows setup instructions
- Verify TUI works in Windows Terminal

---

## Phase 5 — PyInstaller Packaging (.exe / binary)
**Goal:** Zero-install distribution for end users.

- PyInstaller spec file for single-file build
- Windows: `mudbot.exe` — double-click for TUI, or `mudbot.exe --headless`
- Linux: single binary for server deployment
- config.cfg stays external so users can still edit it
- Build instructions added to README

---

## Future Ideas (post-v2)
- Web dashboard (PHP reads SQLite — sessions, players, commands, gossips)
- Discord → MUD relay (two-way, not just MUD → Discord)
- Permission/deny system per player
- Plugin marketplace for community commands
- **Multi-MUD support:** Single bot process manages multiple BBS connections with a
  shared command registry and cross-MUD chat relay. One config per MUD. Designed
  for running HellaMUD and NeXusMUD side by side on PlayPenBBS.
- **Auction chat:** Capture and log auction channel messages, optional Discord relay.
  Same pattern as gossip. Planned after multi-MUD work.
