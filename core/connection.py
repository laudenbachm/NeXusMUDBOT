"""
NeXusMUDBOT - Telnet Connection Manager
Manages the full lifecycle of the bot's BBS connection:

  - Async telnet read/write via telnetlib3
  - Passes raw output (with ANSI) to the web terminal for colorful display
  - Strips ANSI before any text matching or logging
  - Checks always-respond prompts on every received line
  - Drives the login sequence step by step
  - Detects in-game telepath commands and dispatches them
  - Sends periodic keepalive pings to prevent session timeout
  - Sends periodic in-game gossip advertisement messages
  - Automatically reconnects after disconnect

Version: 2026.03.29 11:30P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import asyncio
import logging
import os
import re
from typing import Callable, Optional

import ssl
import certifi
import aiohttp
import telnetlib3

from core.login import LoginSequence
from core.parser import strip_ansi
import commands.registry as cmd_registry

# Load command modules so their @command decorators register into the registry.
# To add new commands: create a file in commands/ and import it here.
import commands.alignment  # noqa: F401 - registers @saint, @good, @evil, etc.
import commands.info       # noqa: F401 - registers @discord

logger = logging.getLogger('mudbot.connection')

# Matches in-game telepath messages directed at the bot.
# Captures: (sender_name, @command, optional_args)
#
# Uses re.search() (not match()) because BBS game lines often bundle
# the HP prompt and the telepath on the same string, e.g.:
#   "[HP=35    ]:   Markey telepaths:     @saint"
#
# The negative lookbehind (?<![A-Za-z]) anchors the sender name to a
# word boundary so we don't accidentally grab mid-word content like "HP".
# Sender names may contain letters, digits, and spaces (e.g. "Just Cause").
TELEPATH_PATTERN = re.compile(
    r'(?<![A-Za-z])([A-Za-z][A-Za-z0-9 ]*?)\s+telepaths:\s+(@\S+)(?:\s+(.*))?',
    re.IGNORECASE
)

# Matches public gossip messages from any player.
# Captures: (sender_name, message)
GOSSIP_PATTERN = re.compile(
    r'(?<![A-Za-z])([A-Za-z][A-Za-z0-9 ]*?)\s+gossips:\s+(.*)',
    re.IGNORECASE
)

# Matches public auction messages from any player.
# Captures: (sender_name, message)
AUCTION_PATTERN = re.compile(
    r'(?<![A-Za-z])([A-Za-z][A-Za-z0-9 ]*?)\s+auctions:\s+(.*)',
    re.IGNORECASE
)

# Matches the realm entry announcement broadcast when a player logs in.
# Captures: (player_name)
REALM_ENTER_PATTERN = re.compile(
    r'(?<![A-Za-z])([A-Za-z][A-Za-z0-9 ]*?)\s+just entered the Realm\.',
    re.IGNORECASE
)

# How long to wait with no new data before flushing the buffer as a prompt.
# BBS prompts often don't end with a newline, so we flush after a short pause.
PROMPT_FLUSH_SECONDS = 0.4


class BotConnection:
    """
    Manages one persistent BBS session, with automatic reconnection.
    Pass an output_callback to receive raw lines for web terminal display.
    """

    def __init__(self, config, db, output_callback: Optional[Callable] = None):
        """
        Args:
            config:           ConfigParser instance loaded from config.cfg.
            db:               Database instance (already connected).
            output_callback:  Optional async function(raw_line: str) called for
                              each line of output. Used by the web terminal to display
                              game text with ANSI colors intact.
        """
        self.config          = config
        self.db              = db
        self.output_callback = output_callback

        self.host              = config.get('bbs', 'host')
        self.port              = config.getint('bbs', 'port', fallback=23)
        self.encoding          = config.get('bbs', 'encoding', fallback='cp437')
        # Terminal type reported during TTYPE negotiation. MajorBBS/Worldgroup
        # sends ANSI color to terminals that identify as 'ansi'. Other values
        # like 'vt100' (telnetlib3's default) cause the BBS to use plain text.
        self.terminal_type     = config.get('bbs', 'terminal_type', fallback='ansi')
        self.keepalive_interval = config.getint('bot', 'keepalive_interval', fallback=120)
        self.reconnect_delay   = config.getint('bot', 'reconnect_delay', fallback=30)

        self.bot_username       = config.get('bbs', 'bot_username')
        # bot_char_name is the bot's in-game character name as it appears in gossip
        # (e.g. "Bot gossips: ..."). May differ from the BBS login username.
        # Falls back to bot_username if not set.
        self.bot_char_name      = config.get('bbs', 'bot_char_name',
                                             fallback=self.bot_username)
        self.discord_link       = config.get('bot', 'discord_link', fallback='')
        self.gossip_ad_message  = config.get('bot', 'gossip_ad_message', fallback='').strip()
        self.gossip_ad_interval = config.getint('bot', 'gossip_ad_interval', fallback=21600)
        self.game_name          = config.get('game', 'name')
        self.welcome_message    = config.get('bot', 'welcome_message', fallback='').strip()

        # Substitute static placeholders in the ad and welcome messages at load time.
        # {username} in the welcome message is substituted at send time (different per player).
        if self.gossip_ad_message:
            self.gossip_ad_message = self.gossip_ad_message.replace('{discord_link}', self.discord_link)
        if self.welcome_message:
            self.welcome_message = (self.welcome_message
                .replace('{discord_link}', self.discord_link)
                .replace('{game_name}',    self.game_name))

        self.login: LoginSequence              = LoginSequence(config)
        self.writer: Optional[telnetlib3.TelnetWriter] = None
        self.session_id: Optional[int]         = None
        self.running:   bool                   = False
        self.connected: bool                   = False
        self._keepalive_task: Optional[asyncio.Task] = None
        self._ad_task: Optional[asyncio.Task]  = None

    # -------------------------------------------------------------------------
    # Sending Data
    # -------------------------------------------------------------------------

    async def send(self, text: str):
        """
        Write text to the BBS. Appends \\r\\n if no newline is present.
        All commands and responses go through here.
        """
        if not self.writer:
            logger.warning("Cannot send — not connected.")
            return

        # Ensure the line ends with a carriage return so the BBS accepts it
        if not text.endswith('\r') and not text.endswith('\n'):
            text += '\r'

        self.writer.write(text)
        logger.debug(f"SENT: {repr(text)}")

    # -------------------------------------------------------------------------
    # Input Processing
    # -------------------------------------------------------------------------

    async def _handle_line(self, raw_line: str):
        """
        Process one line of game output through all stages:
          1. Send raw line (with ANSI) to TUI display callback.
          2. Strip ANSI for logic work.
          3. Log the plain-text line to the database.
          4. Check always-respond prompts (e.g. N/Q/C) — fires every time.
          5. If still in login sequence, advance the login steps.
          6. If in-game, watch for telepath bot commands.
        """
        # Always feed raw output to the web terminal so colors display correctly
        if self.output_callback:
            await self.output_callback(raw_line)

        # Strip ANSI for all logic — we don't want color codes interfering
        clean = strip_ansi(raw_line).strip()
        if not clean:
            return

        # --- Always-respond check ---
        # These fire every time, no matter what state we're in.
        # The (N)onstop/(Q)uit/(C)ontinue? prompt lives here so the bot
        # always answers it, even if it appears multiple times in a session.
        always_response = self.login.check_always_respond(clean)
        if always_response is not None:
            await asyncio.sleep(0.3)  # Brief pause before responding
            await self.send(always_response)

            # BBS systems sometimes send the always-respond prompt and the
            # next login prompt in the same data chunk (no newline between
            # them). After answering the always-respond prompt we also check
            # whether the current login step matches the same line so we don't
            # miss it. This is safe: the server will queue both inputs.
            if not self.login.logged_in:
                login_response = self.login.check_login_step(clean)
                if login_response:
                    await asyncio.sleep(0.2)
                    await self.send(login_response)
            return  # Don't fall through to in-game telepath handling

        # --- Login sequence ---
        # Advance step by step until we're fully logged in.
        if not self.login.logged_in:
            login_response = self.login.check_login_step(clean)
            if login_response:
                await asyncio.sleep(0.3)
                await self.send(login_response)
            return  # Don't process in-game logic until login is complete

        # --- In-game: telepath command detection ---
        match = TELEPATH_PATTERN.search(clean)
        if match:
            sender       = match.group(1).strip()
            command_name = match.group(2).strip()
            args         = match.group(3).strip() if match.group(3) else ''

            logger.info(f"Telepath from '{sender}': {command_name} {args}".strip())

            # Log every telepath message (not just bot commands)
            await self.db.log_telepath(sender, f"{command_name} {args}".strip())

            # Dispatch to the command registry if it's a known bot command
            if command_name.startswith('@'):
                handled = await cmd_registry.dispatch(self, command_name, sender, args)
                if handled:
                    await self.db.log_command(sender, command_name, args, clean)
                else:
                    await self.send(f"/{sender} INVALID COMMAND — for a list of commands type @help\r")
            return

        # --- In-game: gossip logging ---
        gossip_match = GOSSIP_PATTERN.search(clean)
        if gossip_match:
            sender  = gossip_match.group(1).strip()
            message = gossip_match.group(2).strip()
            logger.info(f"Gossip from '{sender}': {message}")
            await self.db.log_gossip(sender, message)

            # Don't relay the bot's own gossips to Discord.
            # Filter by bot_char_name — the in-game name shown in "Name gossips: ..."
            if sender.lower() != self.bot_char_name.lower():
                await self._send_discord_webhook(f"**{sender}** gossips: {message}")
            return

        # --- In-game: auction logging ---
        auction_match = AUCTION_PATTERN.search(clean)
        if auction_match:
            sender  = auction_match.group(1).strip()
            message = auction_match.group(2).strip()
            logger.info(f"Auction from '{sender}': {message}")
            await self.db.log_auction(sender, message)
            await self._send_discord_webhook(f"**{sender}** auctions: {message}")
            return

        # --- In-game: new player welcome ---
        realm_match = REALM_ENTER_PATTERN.search(clean)
        if realm_match and self.welcome_message:
            username = realm_match.group(1).strip()

            # Never send a welcome message to the bot itself
            if username.lower() == self.bot_username.lower():
                return

            should_welcome = await self.db.should_welcome_player(username)
            if should_welcome:
                # Brief delay so the message arrives after the player finishes loading in
                await asyncio.sleep(3)
                msg = self.welcome_message.replace('{username}', username)
                await self.send(f"/{username} {msg}\r")
                logger.info(f"Sent welcome message to new player: {username}")

    async def _send_discord_webhook(self, content: str):
        """
        Post a message to the Discord channel via webhook.
        The webhook URL is set in config.cfg [bot] discord_gossip_webhook.
        If the setting is blank or missing, this does nothing.
        """
        webhook_url = self.config.get('bot', 'discord_gossip_webhook', fallback='').strip()
        if not webhook_url:
            return

        try:
            ssl_ctx = ssl.create_default_context(cafile=certifi.where())
            async with aiohttp.ClientSession() as session:
                async with session.post(webhook_url, json={'content': content}, ssl=ssl_ctx) as resp:
                    if resp.status not in (200, 204):
                        logger.warning(f"Discord webhook returned status {resp.status}")
        except Exception as e:
            logger.warning(f"Discord webhook error: {e}")

    async def _read_loop(self, reader: telnetlib3.TelnetReader):
        """
        Read data from the telnet stream continuously.

        BBS systems send two kinds of output:
          - Text lines ending in \\n  (normal game text, processed immediately)
          - Prompts with NO newline  (waiting for input — detected via timeout)

        We buffer incoming data and flush it after PROMPT_FLUSH_SECONDS of
        silence, which catches prompts that don't end with a newline.
        """
        buffer = ''

        while self.running:
            try:
                # Short read timeout so we can detect silent prompts quickly
                data = await asyncio.wait_for(reader.read(4096), timeout=PROMPT_FLUSH_SECONDS)

                if not data:
                    logger.info("Connection closed by remote host.")
                    break

                buffer += data

            except asyncio.TimeoutError:
                # No new data arrived — if there's something in the buffer it
                # is likely a prompt waiting for our input (no newline).
                if buffer.strip():
                    await self._handle_line(buffer)
                    buffer = ''
                continue

            except Exception as e:
                logger.error(f"Read error: {e}")
                break

            # Respond to ANSI DSR (Device Status Report) queries immediately.
            # MajorBBS/Worldgroup sends \x1b[6n during AUTO-SENSING to confirm
            # the client is an ANSI terminal. It waits for \x1b[row;colR back.
            # Without a timely response the BBS times out and falls back to plain
            # text for the rest of the session. Strip it from the buffer so it is
            # not forwarded to the display.
            if '\x1b[6n' in buffer:
                buffer = buffer.replace('\x1b[6n', '')
                await self.send('\x1b[24;80R')
                logger.debug("Responded to ANSI DSR query with cursor position report.")

            # Process all complete lines (those that end with \\n) right away
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                await self._handle_line(line)

    # -------------------------------------------------------------------------
    # Keepalive
    # -------------------------------------------------------------------------

    async def _keepalive_loop(self):
        """
        Periodically send a blank line to keep the BBS session alive.
        Only sends after login is complete so we don't disrupt the login flow.
        Also checks for a send_cmd.txt file in the bot directory — if found,
        sends each line as a raw command and deletes the file. Useful for
        sending test gossips or admin commands without restarting the bot.
        Interval is set in config.cfg [bot] keepalive_interval.
        """
        cmd_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'send_cmd.txt')
        cmd_file = os.path.normpath(cmd_file)
        while self.running and self.connected:
            await asyncio.sleep(self.keepalive_interval)
            if self.connected and self.login.logged_in:
                logger.debug("Sending keepalive ping.")
                await self.send('\r')
                # Check for queued commands from send_cmd.txt
                if os.path.exists(cmd_file):
                    try:
                        with open(cmd_file, 'r') as f:
                            lines = [l.rstrip('\n') for l in f.readlines() if l.strip()]
                        os.remove(cmd_file)
                        for line in lines:
                            logger.info(f"send_cmd: {line}")
                            await self.send(f"{line}\r")
                    except Exception as e:
                        logger.warning(f"send_cmd.txt error: {e}")

    async def _ad_loop(self):
        """
        Periodically gossip an advertisement message in-game.
        Only runs if gossip_ad_message is set in config.cfg [bot].
        Waits one full interval before the first post so it doesn't fire
        immediately on connect. Interval is set by gossip_ad_interval (seconds).
        """
        if not self.gossip_ad_message:
            return

        logger.info(
            f"Ad loop started. Will gossip every {self.gossip_ad_interval}s: "
            f"'{self.gossip_ad_message}'"
        )

        while self.running and self.connected:
            await asyncio.sleep(self.gossip_ad_interval)
            if self.connected and self.login.logged_in:
                logger.info(f"Sending ad gossip: {self.gossip_ad_message}")
                await self.send(f"gossip {self.gossip_ad_message}\r")

    # -------------------------------------------------------------------------
    # Connect / Reconnect
    # -------------------------------------------------------------------------

    async def _connect_once(self) -> bool:
        """
        Open one telnet session and run until disconnected.
        Returns True if we should reconnect, False if shutting down.
        """
        logger.info(f"Connecting to {self.host}:{self.port} ...")
        try:
            reader, writer = await telnetlib3.open_connection(
                host     = self.host,
                port     = self.port,
                encoding = self.encoding,
                term     = self.terminal_type,
            )
            self.writer    = writer
            self.connected = True
            self.login.reset()

            # Record session start in the database
            self.session_id = await self.db.log_session_start()
            logger.info(f"Connected. Session ID: {self.session_id}")

            # Start keepalive and ad loop as background tasks
            self._keepalive_task = asyncio.create_task(self._keepalive_loop())
            self._ad_task        = asyncio.create_task(self._ad_loop())

            # Read until the connection drops
            await self._read_loop(reader)

        except ConnectionRefusedError:
            logger.error(f"Connection refused by {self.host}:{self.port}")
        except OSError as e:
            logger.error(f"Network error: {e}")
        except Exception as e:
            logger.error(f"Unexpected connection error: {e}")
        finally:
            self.connected = False
            # Cancel background tasks and wait for them to finish so the event
            # loop has no orphaned tasks left when we return.
            for task in (self._keepalive_task, self._ad_task):
                if task and not task.done():
                    task.cancel()
                    try:
                        await task
                    except (asyncio.CancelledError, Exception):
                        pass
            self._keepalive_task = None
            self._ad_task        = None
            if self.session_id:
                await self.db.log_session_end(self.session_id, "Disconnected")
                self.session_id = None
            logger.info("Disconnected.")

        # Return True to trigger a reconnect if we're still supposed to be running
        return self.running

    async def run(self):
        """
        Main run loop. Connects and reconnects automatically until stop() is called.
        """
        self.running = True
        while self.running:
            should_reconnect = await self._connect_once()
            if should_reconnect:
                logger.info(f"Waiting {self.reconnect_delay}s before reconnecting...")
                await asyncio.sleep(self.reconnect_delay)

    def stop(self):
        """Signal the bot to stop after the current session ends."""
        logger.info("Bot stop requested.")
        self.running = False
        if self.writer:
            self.writer.close()
