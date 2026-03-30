"""
NeXusMUDBOT - Embedded Web Terminal Server
Serves an xterm.js browser terminal so sysops can watch and interact with
the bot without needing a compatible local terminal or a separate web server.

The server runs in both normal and headless modes. In normal mode it also
opens the sysop's default browser automatically. In headless mode the URL
is printed to the console so the sysop can connect from any browser.

Game output streams via WebSocket with ANSI codes intact — xterm.js renders
the colors in the browser. Sysops can also type BBS commands in the input bar;
those are forwarded to the BBS exactly as if typed at a telnet prompt.

Port is set in config.cfg [bot] web_port (default 8765).

Version: 2026.03.29 11:30P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import logging
import os
import sys
import webbrowser
from typing import Set

from aiohttp import web, WSMsgType

logger = logging.getLogger('mudbot.web')

# Locate terminal.html whether running from source or as a PyInstaller exe.
# sys._MEIPASS points to the _internal/ folder where PyInstaller extracts data files.
if getattr(sys, 'frozen', False):
    _WEB_DIR = os.path.join(sys._MEIPASS, 'web')
else:
    _WEB_DIR = os.path.dirname(os.path.abspath(__file__))


class WebTerminalServer:
    """
    Embedded aiohttp server that serves the xterm.js terminal page and
    streams bot output to connected browsers via WebSocket.

    Multiple browser tabs can connect at once — all see the same output.
    Any tab can also send commands to the BBS.
    """

    def __init__(self, config, bot_connection, open_browser: bool = True):
        """
        Args:
            config:         ConfigParser instance.
            bot_connection: BotConnection instance.
            open_browser:   If True (default), opens the system browser on start.
                            Pass False in headless mode — the URL is printed instead.
        """
        self.config       = config
        self.bot          = bot_connection
        self.port         = config.getint('bot', 'web_port', fallback=8765)
        self.open_browser = open_browser
        self._clients: Set[web.WebSocketResponse] = set()
        self._runner = None

    # -------------------------------------------------------------------------
    # Output Callback
    # -------------------------------------------------------------------------

    async def output_callback(self, raw_line: str):
        """
        Called by BotConnection for each raw game output line (ANSI included).
        Broadcasts the line to every connected browser client.

        telnetlib3 splits on \\n and discards it, so raw_line ends with \\r only.
        xterm.js needs \\r\\n to both return to column 0 AND advance to the next
        line. Without the \\n every line overwrites the previous one.
        Dead connections are pruned silently.
        """
        # Strip any trailing CR/LF and re-add the proper \r\n pair for xterm.js
        line = raw_line.rstrip('\r\n') + '\r\n'
        # Send as raw UTF-8 bytes (binary WebSocket frame).
        # xterm.js processes Uint8Array as raw UTF-8 with full ANSI support.
        # Text frames (send_str) go through JS string handling which can
        # interfere with ANSI escape sequence detection.
        data = line.encode('utf-8', errors='replace')
        dead = set()
        for ws in list(self._clients):
            try:
                await ws.send_bytes(data)
            except Exception:
                dead.add(ws)
        self._clients -= dead

    # -------------------------------------------------------------------------
    # HTTP / WebSocket Handlers
    # -------------------------------------------------------------------------

    async def _index_handler(self, request: web.Request) -> web.Response:
        """Serve the xterm.js terminal page."""
        html_path = os.path.join(_WEB_DIR, 'terminal.html')
        return web.FileResponse(html_path)

    async def _favicon_handler(self, request: web.Request) -> web.Response:
        """Serve the favicon."""
        favicon_path = os.path.join(_WEB_DIR, 'favicon.ico')
        return web.FileResponse(favicon_path)

    async def _ws_handler(self, request: web.Request) -> web.WebSocketResponse:
        """
        Handle a WebSocket connection from a browser.
        Adds the client to the broadcast set, then listens for text input
        and forwards each message to the BBS via bot.send().
        """
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        self._clients.add(ws)
        logger.info(
            f"Web terminal client connected from {request.remote} "
            f"({len(self._clients)} connected)"
        )

        try:
            async for msg in ws:
                if msg.type == WSMsgType.TEXT and msg.data.strip():
                    await self.bot.send(msg.data)
                elif msg.type == WSMsgType.ERROR:
                    logger.warning(f"WebSocket error: {ws.exception()}")
        except Exception:
            # CancelledError (and anything else) during asyncio shutdown —
            # the connection is gone, nothing useful to do here.
            pass
        finally:
            self._clients.discard(ws)
            logger.info(
                f"Web terminal client disconnected "
                f"({len(self._clients)} remaining)"
            )

        return ws

    # -------------------------------------------------------------------------
    # Lifecycle
    # -------------------------------------------------------------------------

    async def start(self):
        """
        Start the aiohttp web server and open the browser.
        Called once when the bot starts up — runs alongside bot.run() as
        background tasks in the same event loop.
        """
        app = web.Application()
        app.router.add_get('/',            self._index_handler)
        app.router.add_get('/favicon.ico', self._favicon_handler)
        app.router.add_get('/ws',          self._ws_handler)

        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, 'localhost', self.port)
        await site.start()

        url = f'http://localhost:{self.port}/'
        logger.info(f"Web terminal running at {url}")
        print(f"\nWeb terminal: {url}\n")

        if self.open_browser:
            # Normal mode — open the sysop's default browser automatically
            webbrowser.open(url)
        else:
            # Headless mode — just print the URL; sysop connects manually
            print("Running headless — open the URL above in any browser to connect.\n")

    async def stop(self):
        """
        Shut the web server down cleanly.
        Close all active WebSocket connections first so the aiohttp runner
        does not block waiting for them to finish on their own.
        """
        for ws in list(self._clients):
            try:
                await ws.close()
            except Exception:
                pass
        self._clients.clear()
        if self._runner:
            await self._runner.cleanup()
            logger.info("Web terminal server stopped.")
