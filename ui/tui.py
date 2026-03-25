"""
MUDBot - Terminal User Interface
Live TUI built with the Textual framework. Displays game output with
full ANSI color support so the BBS looks exactly as it would in a
real terminal client.

Layout:
  - Header bar with bot name and subtitle
  - Scrollable output panel (ANSI colors rendered via Rich)
  - Status bar showing connection state, uptime, and BBS address
  - Footer with key hints

Version: 2026.03.22 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import asyncio
import logging
from datetime import datetime

from rich.text import Text
from textual.app import App, ComposeResult
from textual.widgets import Footer, Header, Label, RichLog

logger = logging.getLogger('mudbot.tui')


class MudBotApp(App):
    """
    Main Textual application. Starts the bot connection as a background
    task and feeds its output into the scrollable display panel.
    """

    # Minimal CSS for layout and panel styling
    CSS = """
    #output_panel {
        height: 1fr;
        border: solid #00aa00;
        padding: 0 1;
        scrollbar-size: 1 1;
    }

    #status_bar {
        height:     1;
        background: $panel;
        color:      $text-muted;
        padding:    0 1;
    }
    """

    TITLE     = "MUDBot"
    SUB_TITLE = "Created with Love <3 by Mark Laudenbach in Iowa USA!"

    # Keyboard shortcuts shown in the footer
    BINDINGS = [
        ("ctrl+c", "quit", "Quit"),
        ("ctrl+l", "clear_output", "Clear"),
    ]

    def __init__(self, config, bot_connection):
        """
        Args:
            config:         ConfigParser instance.
            bot_connection: BotConnection instance (not yet running).
        """
        super().__init__()
        self.config         = config
        self.bot_connection = bot_connection
        self._start_time    = datetime.now()

    # -------------------------------------------------------------------------
    # Layout
    # -------------------------------------------------------------------------

    def compose(self) -> ComposeResult:
        """Assemble the TUI widgets."""
        yield Header()
        yield RichLog(
            id          = "output_panel",
            highlight   = False,   # Don't auto-highlight — we handle ANSI ourselves
            markup      = False,   # Raw Rich Text objects, not markup strings
            auto_scroll = True,    # Keep scrolled to the bottom as output arrives
        )
        yield Label("Connecting...", id="status_bar")
        yield Footer()

    # -------------------------------------------------------------------------
    # Lifecycle
    # -------------------------------------------------------------------------

    async def on_mount(self):
        """Start the bot connection running in the background once the TUI is ready."""
        self.bot_connection.output_callback = self._on_game_output
        asyncio.create_task(self.bot_connection.run())
        # Kick off a status bar refresh loop
        asyncio.create_task(self._status_refresh_loop())

    # -------------------------------------------------------------------------
    # Output Handling
    # -------------------------------------------------------------------------

    async def _on_game_output(self, raw_line: str):
        """
        Called for every raw line received from the BBS (ANSI codes included).
        Text.from_ansi() converts ANSI color codes to Rich formatted text so
        colors and styles display correctly in the terminal.
        """
        output = self.query_one("#output_panel", RichLog)
        rich_text = Text.from_ansi(raw_line)
        output.write(rich_text)

    # -------------------------------------------------------------------------
    # Status Bar
    # -------------------------------------------------------------------------

    async def _status_refresh_loop(self):
        """Refresh the status bar every second to keep uptime current."""
        while True:
            await asyncio.sleep(1)
            self._update_status_bar()

    def _update_status_bar(self):
        """Recalculate and display the current connection state and uptime."""
        try:
            uptime    = datetime.now() - self._start_time
            hours, r  = divmod(int(uptime.total_seconds()), 3600)
            mins, secs = divmod(r, 60)
            uptime_str = f"{hours:02}:{mins:02}:{secs:02}"

            state = "Connected" if self.bot_connection.connected else "Disconnected"
            bbs   = f"{self.bot_connection.host}:{self.bot_connection.port}"

            self.query_one("#status_bar", Label).update(
                f" {state}  |  Uptime: {uptime_str}  |  BBS: {bbs}"
            )
        except Exception:
            pass  # Ignore errors during shutdown when widgets may be gone

    # -------------------------------------------------------------------------
    # Actions
    # -------------------------------------------------------------------------

    def action_clear_output(self):
        """Clear the output panel (Ctrl+L)."""
        self.query_one("#output_panel", RichLog).clear()

    def action_quit(self):
        """Cleanly stop the bot and exit (Ctrl+C)."""
        self.bot_connection.stop()
        self.exit()
