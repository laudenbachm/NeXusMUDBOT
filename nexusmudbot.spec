# =============================================================================
# NeXusMUDBOT - PyInstaller Build Spec
# Builds two executables from a single spec:
#   NeXusMUDBOT       - main bot (web terminal + headless modes)
#   NeXusMUDBOT-setup - interactive setup wizard
#
# Output is placed in dist/NeXusMUDBOT-VERSION/ as a folder distribution.
# Users copy the entire dist/NeXusMUDBOT-VERSION/ folder to their machine.
# config.cfg (written by setup wizard) lives alongside the executables.
#
# Build:
#   pyinstaller nexusmudbot.spec
#
# Version: 2026.03.31 12:00P
# Created with Love <3 by Mark Laudenbach in Iowa USA!
# =============================================================================

import sys

VERSION = '1.1.2'

# Shared hidden imports needed by the main bot executable
HIDDEN = [
    # Async / networking
    'aiosqlite',
    'aiohttp',
    'aiohttp.connector',
    'aiohttp.client',
    'aiohttp.web',
    'aiosignal',
    'aiohappyeyeballs',
    'frozenlist',
    'multidict',
    'yarl',
    'propcache',
    # Telnet
    'telnetlib3',
    # SSL certificates for HTTPS (Discord webhook)
    'certifi',
    # Bot modules (ensure all submodules are picked up by PyInstaller)
    'core.connection',
    'core.database',
    'core.login',
    'core.parser',
    'commands.registry',
    'commands.alignment',
    'commands.info',
    'commands.money',
    'commands.heal',
    'commands.dice',
    'web.server',
]

# terminal.html must travel with the exe so the web server can serve it.
# PyInstaller places it at _internal/web/terminal.html inside the dist folder.
BOT_DATAS = [
    ('web/terminal.html',  'web'),
    ('web/favicon.ico',    'web'),
    ('web/dashboard.html', 'web'),
]

WIN_ICON = 'icon/Windows Multi.ico'
MAC_ICON = 'icon/Apple Multi.ico'
ICON     = WIN_ICON if sys.platform == 'win32' else MAC_ICON

# =============================================================================
# nexusmudbot — Main Bot
# =============================================================================

bot_a = Analysis(
    ['bot.py'],
    pathex         = ['.'],
    binaries       = [],
    datas          = BOT_DATAS,
    hiddenimports  = HIDDEN,
    hookspath      = [],
    hooksconfig    = {},
    runtime_hooks  = [],
    excludes       = ['tkinter', 'unittest'],
    noarchive      = False,
)

bot_pyz = PYZ(bot_a.pure)

bot_exe = EXE(
    bot_pyz,
    bot_a.scripts,
    [],
    exclude_binaries = True,
    name             = 'NeXusMUDBOT',
    icon             = ICON,
    debug            = False,
    bootloader_ignore_signals = False,
    strip            = False,
    upx              = False,
    console          = True,   # Keep console visible for startup messages and log output
)

# =============================================================================
# nexusmudbot-setup — Setup Wizard
# =============================================================================

setup_a = Analysis(
    ['setup.py'],
    pathex         = ['.'],
    binaries       = [],
    datas          = [],
    hiddenimports  = [],
    hookspath      = [],
    hooksconfig    = {},
    runtime_hooks  = [],
    excludes       = ['tkinter', 'unittest'],
    noarchive      = False,
)

setup_pyz = PYZ(setup_a.pure)

setup_exe = EXE(
    setup_pyz,
    setup_a.scripts,
    [],
    exclude_binaries = True,
    name             = 'NeXusMUDBOT-setup',
    icon             = ICON,
    debug            = False,
    bootloader_ignore_signals = False,
    strip            = False,
    upx              = False,
    console          = True,   # Wizard is entirely text-based
)

# =============================================================================
# Combined output folder — dist/NeXusMUDBOT/
# Both exes share the same dependency folder to keep the total size down.
# =============================================================================

coll = COLLECT(
    # Bot
    bot_exe,
    bot_a.binaries,
    bot_a.zipfiles,
    bot_a.datas,
    # Setup wizard
    setup_exe,
    setup_a.binaries,
    setup_a.zipfiles,
    setup_a.datas,
    strip       = False,
    upx         = False,
    upx_exclude = [],
    name        = f'NeXusMUDBOT-{VERSION}',
)
