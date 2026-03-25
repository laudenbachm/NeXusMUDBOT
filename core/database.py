"""
MUDBot - Database Layer
Manages all MySQL/MariaDB logging. Logs everything from day one so
future features (PHP web display, stats, history) have full data to
work with.

Tables created automatically on first run:
  sessions   - bot uptime and disconnect tracking
  players    - every player the bot has interacted with
  commands   - every bot command received, who sent it, when
  telepaths  - all telepath messages (not just bot commands)
  game_log   - raw parsed game output lines

Version: 2026.03.24 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
from datetime import datetime
from typing import Optional

import aiomysql

logger = logging.getLogger('mudbot.database')


class Database:
    """
    Async MySQL connection pool wrapper.
    Handles table creation and all insert/update operations.
    """

    def __init__(self, config):
        self.host     = config.get('database', 'host')
        self.port     = config.getint('database', 'port', fallback=3306)
        self.db       = config.get('database', 'database')
        self.user     = config.get('database', 'username')
        self.password = config.get('database', 'password')
        self.pool: Optional[aiomysql.Pool] = None

    # -------------------------------------------------------------------------
    # Connection Management
    # -------------------------------------------------------------------------

    async def connect(self):
        """Open the async connection pool and ensure all tables exist."""
        self.pool = await aiomysql.create_pool(
            host       = self.host,
            port       = self.port,
            db         = self.db,
            user       = self.user,
            password   = self.password,
            autocommit = True,
            minsize    = 1,
            maxsize    = 5,
        )
        logger.info("Database connection pool opened.")
        await self._create_tables()

    async def disconnect(self):
        """Close the connection pool gracefully."""
        if self.pool:
            self.pool.close()
            await self.pool.wait_closed()
            logger.info("Database connection pool closed.")

    # -------------------------------------------------------------------------
    # Table Creation
    # -------------------------------------------------------------------------

    async def _create_tables(self):
        """
        Create all logging tables if they do not already exist.
        Safe to run on every startup — uses CREATE TABLE IF NOT EXISTS.
        The aiomysql "table already exists" warnings are suppressed here
        since they are expected and harmless after the first run.
        """
        import warnings

        # Suppress the harmless "table already exists" warnings from aiomysql
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            async with self.pool.acquire() as conn:
                async with conn.cursor() as cur:

                    # Bot session tracking (connect/disconnect times and reasons)
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS sessions (
                            id                INT AUTO_INCREMENT PRIMARY KEY,
                            connected_at      DATETIME     NOT NULL,
                            disconnected_at   DATETIME,
                            disconnect_reason VARCHAR(255),
                            INDEX idx_connected (connected_at)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

                    # Every player the bot has ever interacted with
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS players (
                            id                 INT AUTO_INCREMENT PRIMARY KEY,
                            username           VARCHAR(100) NOT NULL UNIQUE,
                            first_seen         DATETIME     NOT NULL,
                            last_seen          DATETIME     NOT NULL,
                            last_alignment     VARCHAR(50),
                            last_lawful_status VARCHAR(50),
                            command_count      INT          DEFAULT 0,
                            welcomed           TINYINT(1)   NOT NULL DEFAULT 0,
                            INDEX idx_username  (username),
                            INDEX idx_last_seen (last_seen)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

                    # Add welcomed column to existing installs that predate this feature
                    await cur.execute("""
                        ALTER TABLE players
                        ADD COLUMN IF NOT EXISTS welcomed TINYINT(1) NOT NULL DEFAULT 0;
                    """)

                    # Every bot command received (who, what, when, full raw line)
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS commands (
                            id          INT AUTO_INCREMENT PRIMARY KEY,
                            received_at DATETIME     NOT NULL,
                            player      VARCHAR(100) NOT NULL,
                            command     VARCHAR(100) NOT NULL,
                            arguments   VARCHAR(500),
                            raw_line    TEXT,
                            INDEX idx_player   (player),
                            INDEX idx_command  (command),
                            INDEX idx_received (received_at)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

                    # All telepath messages seen (not just bot commands)
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS telepaths (
                            id          INT AUTO_INCREMENT PRIMARY KEY,
                            received_at DATETIME     NOT NULL,
                            sender      VARCHAR(100) NOT NULL,
                            message     TEXT         NOT NULL,
                            INDEX idx_sender   (sender),
                            INDEX idx_received (received_at)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

                    # All public gossip messages from all players
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS gossips (
                            id          INT AUTO_INCREMENT PRIMARY KEY,
                            received_at DATETIME     NOT NULL,
                            sender      VARCHAR(100) NOT NULL,
                            message     TEXT         NOT NULL,
                            INDEX idx_sender   (sender),
                            INDEX idx_received (received_at)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

                    # Raw game output lines for full session history
                    await cur.execute("""
                        CREATE TABLE IF NOT EXISTS game_log (
                            id        BIGINT AUTO_INCREMENT PRIMARY KEY,
                            logged_at DATETIME    NOT NULL,
                            line      TEXT        NOT NULL,
                            line_type VARCHAR(50),
                            INDEX idx_logged (logged_at),
                            INDEX idx_type   (line_type)
                        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
                    """)

        logger.info("Database tables verified.")

    # -------------------------------------------------------------------------
    # Logging Methods
    # -------------------------------------------------------------------------

    async def log_session_start(self) -> int:
        """
        Record that the bot connected. Returns the new session ID so
        log_session_end can close it later.
        """
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO sessions (connected_at) VALUES (%s)",
                    (datetime.utcnow(),)
                )
                return cur.lastrowid

    async def log_session_end(self, session_id: int, reason: str = "Unknown"):
        """Record the disconnect time and reason for a session."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """UPDATE sessions
                       SET disconnected_at = %s, disconnect_reason = %s
                       WHERE id = %s""",
                    (datetime.utcnow(), reason, session_id)
                )

    async def log_command(self, player: str, command: str, arguments: str, raw_line: str):
        """
        Log a bot command and update the player's record.
        Creates the player row if this is their first interaction.
        """
        now = datetime.utcnow()
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                # Log the command itself
                await cur.execute(
                    """INSERT INTO commands (received_at, player, command, arguments, raw_line)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (now, player, command, arguments, raw_line)
                )
                # Upsert player row — increment their command count
                await cur.execute(
                    """INSERT INTO players (username, first_seen, last_seen, command_count)
                       VALUES (%s, %s, %s, 1)
                       ON DUPLICATE KEY UPDATE
                           last_seen     = %s,
                           command_count = command_count + 1""",
                    (player, now, now, now)
                )

    async def log_telepath(self, sender: str, message: str):
        """Log any telepath message, including non-command ones."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO telepaths (received_at, sender, message) VALUES (%s, %s, %s)",
                    (datetime.utcnow(), sender, message)
                )

    async def log_gossip(self, sender: str, message: str):
        """Log a public gossip message."""
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO gossips (received_at, sender, message) VALUES (%s, %s, %s)",
                    (datetime.utcnow(), sender, message)
                )

    async def log_player_alignment(self, username: str, alignment: str):
        """
        Update a player's alignment in the players table.
        Creates the player row if they have not been seen before.
        """
        now = datetime.utcnow()
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """INSERT INTO players (username, first_seen, last_seen, last_alignment)
                       VALUES (%s, %s, %s, %s)
                       ON DUPLICATE KEY UPDATE
                           last_seen      = %s,
                           last_alignment = %s""",
                    (username, now, now, alignment, now, alignment)
                )

    async def get_player_stats(self, username: str) -> Optional[dict]:
        """
        Fetch a player's stats from the players table.
        Returns a dict with command_count, first_seen, last_seen, and last_alignment,
        or None if the player has never interacted with the bot.
        """
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """SELECT command_count, first_seen, last_seen, last_alignment
                       FROM players WHERE username = %s""",
                    (username,)
                )
                row = await cur.fetchone()
                if row:
                    return {
                        'command_count': row[0],
                        'first_seen':    row[1],
                        'last_seen':     row[2],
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
        now = datetime.utcnow()
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                # Insert player if new; if already exists just update last_seen
                await cur.execute(
                    """INSERT INTO players (username, first_seen, last_seen, welcomed)
                       VALUES (%s, %s, %s, 0)
                       ON DUPLICATE KEY UPDATE last_seen = %s""",
                    (username, now, now, now)
                )
                # Check their welcomed status
                await cur.execute(
                    "SELECT welcomed FROM players WHERE username = %s",
                    (username,)
                )
                row = await cur.fetchone()
                if row and row[0] == 0:
                    # Mark as welcomed so we never send it again
                    await cur.execute(
                        "UPDATE players SET welcomed = 1 WHERE username = %s",
                        (username,)
                    )
                    return True
                return False

    async def log_game_line(self, line: str, line_type: str = 'general'):
        """
        Log a single line of plain-text game output.
        line_type can be used to tag lines (e.g. 'telepath', 'system', 'general').
        """
        async with self.pool.acquire() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "INSERT INTO game_log (logged_at, line, line_type) VALUES (%s, %s, %s)",
                    (datetime.utcnow(), line, line_type)
                )
