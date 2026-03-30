"""
NeXusMUDBOT - Database Layer
Manages all SQLite logging via aiosqlite. No database server required —
the database is a single .db file in the bot directory, created automatically
on first run.

Tables created automatically on first run:
  sessions   - bot uptime and disconnect tracking
  players    - every player the bot has interacted with
  commands   - every bot command received, who sent it, when
  telepaths  - all telepath messages (not just bot commands)
  gossips    - all public gossip messages from all players
  game_log   - raw parsed game output lines (reserved, not currently written)

Version: 2026.03.30 12:00A
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
import os
import sys
from datetime import datetime
from typing import Optional

import aiosqlite

logger = logging.getLogger('mudbot.database')

# Default database file path — sits alongside the bot exe / bot.py.
# When frozen by PyInstaller, __file__ points into _internal/ so we use
# sys.executable instead to find the directory the exe actually lives in.
if getattr(sys, 'frozen', False):
    _BASE_DIR = os.path.dirname(sys.executable)
else:
    _BASE_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

_DEFAULT_DB = os.path.join(_BASE_DIR, 'mudbot.db')


class Database:
    """
    Async SQLite wrapper using aiosqlite.
    Handles table creation and all insert/update operations.
    No credentials or server needed — just a file path.
    """

    def __init__(self, config):
        # Path can be overridden in config.cfg [database] path = /custom/path.db
        # Defaults to mudbot.db in the bot directory if not set.
        self.db_path = config.get('database', 'path', fallback=_DEFAULT_DB)
        self.conn: Optional[aiosqlite.Connection] = None

    # -------------------------------------------------------------------------
    # Connection Management
    # -------------------------------------------------------------------------

    async def connect(self):
        """Open the SQLite connection and ensure all tables exist."""
        self.conn = await aiosqlite.connect(self.db_path)
        self.conn.row_factory = aiosqlite.Row
        # WAL mode allows reads while writes are in progress (better performance)
        await self.conn.execute("PRAGMA journal_mode=WAL")
        await self.conn.execute("PRAGMA foreign_keys=ON")
        logger.info(f"SQLite database opened: {self.db_path}")
        await self._create_tables()
        await self._close_orphaned_sessions()

    async def disconnect(self):
        """Close the SQLite connection gracefully."""
        if self.conn:
            await self.conn.close()
            logger.info("SQLite database closed.")

    # -------------------------------------------------------------------------
    # Table Creation
    # -------------------------------------------------------------------------

    async def _create_tables(self):
        """
        Create all logging tables and indexes if they do not already exist.
        Safe to run on every startup — uses CREATE TABLE/INDEX IF NOT EXISTS.
        """
        await self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                connected_at      TEXT NOT NULL,
                disconnected_at   TEXT,
                disconnect_reason TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_connected
                ON sessions (connected_at);

            CREATE TABLE IF NOT EXISTS players (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                username           TEXT NOT NULL UNIQUE,
                first_seen         TEXT NOT NULL,
                last_seen          TEXT NOT NULL,
                last_alignment     TEXT,
                last_lawful_status TEXT,
                command_count      INTEGER NOT NULL DEFAULT 0,
                welcomed           INTEGER NOT NULL DEFAULT 0
            );
            CREATE INDEX IF NOT EXISTS idx_players_username
                ON players (username);
            CREATE INDEX IF NOT EXISTS idx_players_last_seen
                ON players (last_seen);

            CREATE TABLE IF NOT EXISTS commands (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                received_at TEXT NOT NULL,
                player      TEXT NOT NULL,
                command     TEXT NOT NULL,
                arguments   TEXT,
                raw_line    TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_commands_player
                ON commands (player);
            CREATE INDEX IF NOT EXISTS idx_commands_command
                ON commands (command);
            CREATE INDEX IF NOT EXISTS idx_commands_received
                ON commands (received_at);

            CREATE TABLE IF NOT EXISTS telepaths (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                received_at TEXT NOT NULL,
                sender      TEXT NOT NULL,
                message     TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_telepaths_sender
                ON telepaths (sender);
            CREATE INDEX IF NOT EXISTS idx_telepaths_received
                ON telepaths (received_at);

            CREATE TABLE IF NOT EXISTS gossips (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                received_at TEXT NOT NULL,
                sender      TEXT NOT NULL,
                message     TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_gossips_sender
                ON gossips (sender);
            CREATE INDEX IF NOT EXISTS idx_gossips_received
                ON gossips (received_at);

            CREATE TABLE IF NOT EXISTS auctions (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                received_at TEXT NOT NULL,
                sender      TEXT NOT NULL,
                message     TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_auctions_sender
                ON auctions (sender);
            CREATE INDEX IF NOT EXISTS idx_auctions_received
                ON auctions (received_at);

            CREATE TABLE IF NOT EXISTS game_log (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                logged_at TEXT NOT NULL,
                line      TEXT NOT NULL,
                line_type TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_game_log_logged
                ON game_log (logged_at);
            CREATE INDEX IF NOT EXISTS idx_game_log_type
                ON game_log (line_type);
        """)
        await self.conn.commit()
        logger.info("Database tables verified.")

    async def _close_orphaned_sessions(self):
        """
        Close any sessions left open from a previous hard-kill (e.g. closing
        the console window). These rows have a connected_at but no disconnected_at,
        meaning the process was terminated before the finally block could run.
        """
        cur = await self.conn.execute(
            "SELECT COUNT(*) FROM sessions WHERE disconnected_at IS NULL"
        )
        row = await cur.fetchone()
        count = row[0] if row else 0
        if count:
            await self.conn.execute(
                """UPDATE sessions
                   SET disconnected_at = connected_at, disconnect_reason = 'Terminated'
                   WHERE disconnected_at IS NULL"""
            )
            await self.conn.commit()
            logger.warning(f"Closed {count} orphaned session(s) from a previous hard-kill.")

    # -------------------------------------------------------------------------
    # Logging Methods
    # -------------------------------------------------------------------------

    async def log_session_start(self) -> int:
        """
        Record that the bot connected. Returns the new session ID so
        log_session_end can close it later.
        """
        cur = await self.conn.execute(
            "INSERT INTO sessions (connected_at) VALUES (?)",
            (datetime.utcnow().isoformat(),)
        )
        await self.conn.commit()
        return cur.lastrowid

    async def log_session_end(self, session_id: int, reason: str = "Unknown"):
        """Record the disconnect time and reason for a session."""
        await self.conn.execute(
            """UPDATE sessions
               SET disconnected_at = ?, disconnect_reason = ?
               WHERE id = ?""",
            (datetime.utcnow().isoformat(), reason, session_id)
        )
        await self.conn.commit()

    async def log_command(self, player: str, command: str, arguments: str, raw_line: str):
        """
        Log a bot command and update the player's record.
        Creates the player row if this is their first interaction.
        """
        now = datetime.utcnow().isoformat()
        await self.conn.execute(
            """INSERT INTO commands (received_at, player, command, arguments, raw_line)
               VALUES (?, ?, ?, ?, ?)""",
            (now, player, command, arguments, raw_line)
        )
        # Upsert player row — create if new, increment command count if existing
        await self.conn.execute(
            """INSERT INTO players (username, first_seen, last_seen, command_count)
               VALUES (?, ?, ?, 1)
               ON CONFLICT(username) DO UPDATE SET
                   last_seen     = excluded.last_seen,
                   command_count = command_count + 1""",
            (player, now, now)
        )
        await self.conn.commit()

    async def log_telepath(self, sender: str, message: str):
        """Log any telepath message, including non-command ones."""
        await self.conn.execute(
            "INSERT INTO telepaths (received_at, sender, message) VALUES (?, ?, ?)",
            (datetime.utcnow().isoformat(), sender, message)
        )
        await self.conn.commit()

    async def log_gossip(self, sender: str, message: str):
        """Log a public gossip message."""
        await self.conn.execute(
            "INSERT INTO gossips (received_at, sender, message) VALUES (?, ?, ?)",
            (datetime.utcnow().isoformat(), sender, message)
        )
        await self.conn.commit()

    async def log_auction(self, sender: str, message: str):
        """Log a public auction message."""
        await self.conn.execute(
            "INSERT INTO auctions (received_at, sender, message) VALUES (?, ?, ?)",
            (datetime.utcnow().isoformat(), sender, message)
        )
        await self.conn.commit()

    async def log_player_alignment(self, username: str, alignment: str):
        """
        Update a player's alignment in the players table.
        Creates the player row if they have not been seen before.
        """
        now = datetime.utcnow().isoformat()
        await self.conn.execute(
            """INSERT INTO players (username, first_seen, last_seen, last_alignment)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(username) DO UPDATE SET
                   last_seen      = excluded.last_seen,
                   last_alignment = excluded.last_alignment""",
            (username, now, now, alignment)
        )
        await self.conn.commit()

    async def get_player_stats(self, username: str) -> Optional[dict]:
        """
        Fetch a player's stats from the players table.
        Returns a dict with command_count, first_seen, last_seen, and
        last_alignment, or None if the player has never interacted with the bot.
        """
        cur = await self.conn.execute(
            """SELECT command_count, first_seen, last_seen, last_alignment
               FROM players WHERE username = ?""",
            (username,)
        )
        row = await cur.fetchone()
        if row:
            return {
                'command_count':  row[0],
                'first_seen':     row[1],
                'last_seen':      row[2],
                'last_alignment': row[3],
            }
        return None

    async def should_welcome_player(self, username: str) -> bool:
        """
        Check whether this player should receive a first-time welcome message.

        Inserts the player into the players table if they are new (welcomed=0).
        If they have not been welcomed yet, marks them as welcomed and returns True.
        If they have already been welcomed, returns False.

        This ensures the welcome message is sent exactly once per player, ever.
        """
        now = datetime.utcnow().isoformat()
        # Insert player if new; if already exists just update last_seen
        await self.conn.execute(
            """INSERT INTO players (username, first_seen, last_seen, welcomed)
               VALUES (?, ?, ?, 0)
               ON CONFLICT(username) DO UPDATE SET last_seen = excluded.last_seen""",
            (username, now, now)
        )
        await self.conn.commit()
        # Check their welcomed flag
        cur = await self.conn.execute(
            "SELECT welcomed FROM players WHERE username = ?",
            (username,)
        )
        row = await cur.fetchone()
        if row and row[0] == 0:
            # Mark as welcomed so we never send it again
            await self.conn.execute(
                "UPDATE players SET welcomed = 1 WHERE username = ?",
                (username,)
            )
            await self.conn.commit()
            return True
        return False

    async def log_game_line(self, line: str, line_type: str = 'general'):
        """
        Log a single line of plain-text game output.
        line_type can tag lines (e.g. 'telepath', 'system', 'general').
        Reserved for future use — not currently called by the bot.
        """
        await self.conn.execute(
            "INSERT INTO game_log (logged_at, line, line_type) VALUES (?, ?, ?)",
            (datetime.utcnow().isoformat(), line, line_type)
        )
        await self.conn.commit()
