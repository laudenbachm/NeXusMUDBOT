"""
NeXusMUDBOT - Embedded Web Server
Serves the xterm.js terminal, the sysop dashboard, and JSON API endpoints —
all from a single aiohttp server on web_port (default 8765).

Routes:
  GET  /             -> dashboard.html (Basic Auth required)
  GET  /terminal     -> terminal.html  (Basic Auth required)
  GET  /favicon.ico  -> favicon.ico
  WS   /ws           -> WebSocket terminal feed
  GET  /dashboard    -> dashboard.html (Basic Auth required, same as /)
  GET  /api/players  -> JSON (Basic Auth required)
  GET  /api/commands
  GET  /api/gossips
  GET  /api/auctions
  GET  /api/sessions
  GET  /api/money_log
  GET  /api/heal_log

Basic Auth uses [bbs] bot_username / bot_password from config.cfg.
/ws and /favicon.ico are exempt (browsers cannot set auth headers on
WebSocket upgrades; the page that opens the socket is already protected).

Version: 2026.03.31 12:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import base64
import logging
import os
import sys
import webbrowser
from typing import Set

from aiohttp import web, WSMsgType

logger = logging.getLogger('mudbot.web')

# Locate web assets whether running from source or as a PyInstaller exe.
if getattr(sys, 'frozen', False):
    _WEB_DIR = os.path.join(sys._MEIPASS, 'web')
else:
    _WEB_DIR = os.path.dirname(os.path.abspath(__file__))


class WebTerminalServer:
    """
    Embedded aiohttp server that serves the terminal page, the sysop
    dashboard, and the JSON API. Streams bot output to connected browsers
    via WebSocket. Multiple tabs can connect simultaneously.
    """

    def __init__(self, config, bot_connection, open_browser: bool = True):
        """
        Args:
            config:         ConfigParser instance.
            bot_connection: BotConnection instance (has .db and .send()).
            open_browser:   If True, opens the system browser on start.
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
        Broadcasts the line to every connected browser client as binary UTF-8.

        telnetlib3 strips the trailing \\n, so we add \\r\\n back so xterm.js
        advances to the next line instead of overwriting the current one.
        Dead connections are pruned silently.
        """
        line = raw_line.rstrip('\r\n') + '\r\n'
        data = line.encode('utf-8', errors='replace')
        dead = set()
        for ws in list(self._clients):
            try:
                await ws.send_bytes(data)
            except Exception:
                dead.add(ws)
        self._clients -= dead

    # -------------------------------------------------------------------------
    # Auth Helper
    # -------------------------------------------------------------------------

    def _check_auth(self, request: web.Request) -> bool:
        """
        Validate HTTP Basic Auth credentials against the bot's BBS login.
        Returns True if the request carries valid credentials, False otherwise.
        """
        auth_header = request.headers.get('Authorization', '')
        if not auth_header.startswith('Basic '):
            return False
        try:
            decoded   = base64.b64decode(auth_header[6:]).decode('utf-8', errors='replace')
            user, _, pwd = decoded.partition(':')
            expected_user = self.config.get('bbs', 'bot_username', fallback='')
            expected_pwd  = self.config.get('bbs', 'bot_password', fallback='')
            return user.lower() == expected_user.lower() and pwd == expected_pwd
        except Exception:
            return False

    def _auth_required(self) -> web.Response:
        """Return a 401 response that triggers the browser's Basic Auth dialog."""
        return web.Response(
            status=401,
            headers={'WWW-Authenticate': 'Basic realm="NeXusMUDBOT Dashboard"'},
            text='Unauthorized'
        )

    # -------------------------------------------------------------------------
    # HTTP / WebSocket Handlers
    # -------------------------------------------------------------------------

    async def _index_handler(self, request: web.Request) -> web.Response:
        """Serve the sysop dashboard at / (auth required)."""
        if not self._check_auth(request):
            return self._auth_required()
        return web.FileResponse(os.path.join(_WEB_DIR, 'dashboard.html'))

    async def _terminal_handler(self, request: web.Request) -> web.Response:
        """Serve the xterm.js terminal page at /terminal (auth required)."""
        if not self._check_auth(request):
            return self._auth_required()
        return web.FileResponse(os.path.join(_WEB_DIR, 'terminal.html'))

    async def _favicon_handler(self, request: web.Request) -> web.Response:
        """Serve the favicon (no auth required)."""
        return web.FileResponse(os.path.join(_WEB_DIR, 'favicon.ico'))

    async def _dashboard_handler(self, request: web.Request) -> web.Response:
        """Serve the sysop dashboard page (auth required)."""
        if not self._check_auth(request):
            return self._auth_required()
        return web.FileResponse(os.path.join(_WEB_DIR, 'dashboard.html'))

    async def _ws_handler(self, request: web.Request) -> web.WebSocketResponse:
        """
        Handle a WebSocket connection from a browser terminal tab.
        Adds the client to the broadcast set and forwards typed input to the BBS.
        Not protected by Basic Auth — browsers cannot set auth headers on WebSocket
        upgrades; the terminal page that opens the socket is already protected.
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
            pass
        finally:
            self._clients.discard(ws)
            logger.info(
                f"Web terminal client disconnected ({len(self._clients)} remaining)"
            )
        return ws

    # -------------------------------------------------------------------------
    # API Helpers
    # -------------------------------------------------------------------------

    def _get_query_params(self, request: web.Request) -> dict:
        """Extract and clean the common dashboard query parameters from the request."""
        q = request.rel_url.query
        limit = max(1, min(int(q.get('limit', 100)), 500))
        return {
            'player':    q.get('player', '').strip() or None,
            'command':   q.get('command', '').strip() or None,
            'from_date': q.get('from_date', '').strip() or None,
            'to_date':   q.get('to_date', '').strip() or None,
            'limit':     limit,
        }

    def _api_response(self, rows: list, total: int) -> web.Response:
        """Package query results as a JSON API response."""
        return web.json_response({'rows': rows, 'count': len(rows), 'total': total})

    # -------------------------------------------------------------------------
    # API Route Handlers
    # -------------------------------------------------------------------------

    async def _api_players(self, request: web.Request) -> web.Response:
        """Return player records as JSON. Supports player and limit params."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_players(
            player=p['player'], limit=p['limit']
        )
        return self._api_response(rows, total)

    async def _api_commands(self, request: web.Request) -> web.Response:
        """Return command log as JSON. Supports player, command, date range, limit."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_commands(
            player=p['player'], command=p['command'],
            from_date=p['from_date'], to_date=p['to_date'], limit=p['limit']
        )
        return self._api_response(rows, total)

    async def _api_gossips(self, request: web.Request) -> web.Response:
        """Return gossip log as JSON. Supports player, date range, limit."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_gossips(
            player=p['player'], from_date=p['from_date'],
            to_date=p['to_date'], limit=p['limit']
        )
        return self._api_response(rows, total)

    async def _api_auctions(self, request: web.Request) -> web.Response:
        """Return auction log as JSON. Supports player, date range, limit."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_auctions(
            player=p['player'], from_date=p['from_date'],
            to_date=p['to_date'], limit=p['limit']
        )
        return self._api_response(rows, total)

    async def _api_sessions(self, request: web.Request) -> web.Response:
        """Return session log as JSON. Supports date range and limit."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_sessions(
            from_date=p['from_date'], to_date=p['to_date'], limit=p['limit']
        )
        return self._api_response(rows, total)

    async def _api_money_log(self, request: web.Request) -> web.Response:
        """Return free-coin grant log as JSON. Supports player, date range, limit."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_money_log(
            player=p['player'], from_date=p['from_date'],
            to_date=p['to_date'], limit=p['limit']
        )
        return self._api_response(rows, total)

    async def _api_heal_log(self, request: web.Request) -> web.Response:
        """Return heal log as JSON. Supports player, date range, limit."""
        if not self._check_auth(request):
            return self._auth_required()
        p = self._get_query_params(request)
        rows, total = await self.bot.db.query_heal_log(
            player=p['player'], from_date=p['from_date'],
            to_date=p['to_date'], limit=p['limit']
        )
        return self._api_response(rows, total)

    # -------------------------------------------------------------------------
    # Lifecycle
    # -------------------------------------------------------------------------

    async def start(self):
        """
        Start the aiohttp web server and optionally open the browser.
        Registers all routes — terminal, dashboard, and API endpoints.
        """
        app = web.Application()
        app.router.add_get('/',                self._index_handler)
        app.router.add_get('/terminal',        self._terminal_handler)
        app.router.add_get('/favicon.ico',     self._favicon_handler)
        app.router.add_get('/ws',              self._ws_handler)
        app.router.add_get('/dashboard',       self._dashboard_handler)
        app.router.add_get('/api/players',     self._api_players)
        app.router.add_get('/api/commands',    self._api_commands)
        app.router.add_get('/api/gossips',     self._api_gossips)
        app.router.add_get('/api/auctions',    self._api_auctions)
        app.router.add_get('/api/sessions',    self._api_sessions)
        app.router.add_get('/api/money_log',   self._api_money_log)
        app.router.add_get('/api/heal_log',    self._api_heal_log)

        self._runner = web.AppRunner(app, access_log=None)
        await self._runner.setup()
        site = web.TCPSite(self._runner, 'localhost', self.port)
        await site.start()

        dashboard_url = f'http://localhost:{self.port}/'
        logger.info(f"Dashboard running at {dashboard_url}")
        print(f"\nDashboard: {dashboard_url}\n")

        if self.open_browser:
            import asyncio
            asyncio.create_task(self._maybe_open_browser(dashboard_url))
        else:
            print("Running headless — open the URLs above in any browser.\n")

    async def _maybe_open_browser(self, url: str):
        """
        Open the browser only if no existing tab reconnects within 2 seconds.
        When the bot restarts, any already-open terminal tab reconnects via
        WebSocket almost immediately. If a client shows up in that window we
        know a browser is already open and skip launching another one.
        """
        import asyncio
        await asyncio.sleep(2.0)
        if not self._clients:
            logger.debug("No existing browser tab detected — opening browser.")
            webbrowser.open(url)
        else:
            logger.debug("Existing browser tab reconnected — skipping browser open.")

    async def stop(self):
        """
        Shut the web server down cleanly.
        Close all active WebSocket connections before tearing down the runner.
        """
        for ws in list(self._clients):
            try:
                await ws.close()
            except Exception:
                pass
        self._clients.clear()
        if self._runner:
            await self._runner.cleanup()
            logger.info("Web server stopped.")
