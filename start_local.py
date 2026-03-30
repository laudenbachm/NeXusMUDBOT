"""
NeXusMUDBOT - Local Start/Stop
Starts, stops, or checks the status of the bot running locally on this machine.
Works on both Windows and Linux — no remote server or SSH needed.

The bot runs as a background process. Its PID is saved to mudbot.pid so it
can be stopped cleanly later.

Usage:
    python start_local.py            # Start the bot (headless)
    python start_local.py --stop     # Stop the running bot
    python start_local.py --status   # Show whether the bot is running
    python start_local.py --log      # Tail the live log (Ctrl+C to stop)

Version: 2026.03.29 5:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import argparse
import os
import subprocess
import sys
import time

# Frozen-aware base directory — works whether run as a script or compiled exe.
# When frozen (compiled exe), launch nexusmudbot.exe as the bot process.
# When running as a script, launch bot.py with the same interpreter.
if getattr(sys, 'frozen', False):
    BOT_DIR    = os.path.dirname(sys.executable)
    _exe_name  = 'nexusmudbot.exe' if sys.platform == 'win32' else 'nexusmudbot'
    BOT_SCRIPT = os.path.join(BOT_DIR, _exe_name)
    BOT_CMD    = [BOT_SCRIPT, '--headless']
else:
    BOT_DIR    = os.path.dirname(os.path.abspath(__file__))
    BOT_SCRIPT = os.path.join(BOT_DIR, 'bot.py')
    BOT_CMD    = [sys.executable, BOT_SCRIPT, '--headless']
PID_FILE = os.path.join(BOT_DIR, 'mudbot.pid')
LOG_FILE = os.path.join(BOT_DIR, 'mudbot.log')


# =============================================================================
# Helpers
# =============================================================================

def read_pid() -> int | None:
    """Read the saved PID from mudbot.pid. Returns None if not found."""
    try:
        with open(PID_FILE, 'r') as f:
            return int(f.read().strip())
    except (FileNotFoundError, ValueError):
        return None


def is_running(pid: int) -> bool:
    """Check whether a process with the given PID is currently running."""
    if pid is None:
        return False
    try:
        if sys.platform == 'win32':
            # On Windows, use tasklist to check by PID
            result = subprocess.run(
                ['tasklist', '/fi', f'PID eq {pid}'],
                capture_output=True, text=True
            )
            return str(pid) in result.stdout
        else:
            # On Linux/Mac, os.kill with signal 0 checks existence without killing
            os.kill(pid, 0)
            return True
    except (ProcessLookupError, PermissionError, OSError):
        return False


# =============================================================================
# Commands
# =============================================================================

def cmd_start():
    """Start the bot as a background headless process."""
    pid = read_pid()
    if pid and is_running(pid):
        print(f"Bot is already running (PID {pid}).")
        return

    print("Starting NeXusMUDBOT in headless mode ...")

    if sys.platform == 'win32':
        # On Windows, start a detached process in a new console window
        proc = subprocess.Popen(
            BOT_CMD,
            cwd            = BOT_DIR,
            creationflags  = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            stdout         = subprocess.DEVNULL,
            stderr         = subprocess.DEVNULL,
            stdin          = subprocess.DEVNULL,
        )
    else:
        # On Linux, start detached and redirect output to the log
        log_fd = open(LOG_FILE, 'a')
        proc = subprocess.Popen(
            BOT_CMD,
            cwd    = BOT_DIR,
            stdout = log_fd,
            stderr = log_fd,
            stdin  = subprocess.DEVNULL,
            start_new_session = True,
        )

    with open(PID_FILE, 'w') as f:
        f.write(str(proc.pid))

    time.sleep(2)

    if is_running(proc.pid):
        print(f"Bot started successfully (PID {proc.pid}).")
        print(f"Log file: {LOG_FILE}")
        print()
        print("To watch the log:   python start_local.py --log")
        print("To stop the bot:    python start_local.py --stop")
    else:
        print("WARNING: Bot process exited immediately. Check the log for errors:")
        print(f"  {LOG_FILE}")


def cmd_stop():
    """Stop the running bot process."""
    pid = read_pid()
    if not pid or not is_running(pid):
        print("Bot is not running.")
        if os.path.exists(PID_FILE):
            os.remove(PID_FILE)
        return

    print(f"Stopping bot (PID {pid}) ...")
    try:
        if sys.platform == 'win32':
            subprocess.run(['taskkill', '/pid', str(pid), '/f'], capture_output=True)
        else:
            import signal
            os.kill(pid, signal.SIGTERM)
    except OSError as e:
        print(f"Error stopping bot: {e}")
        return

    # Wait up to 5 seconds for it to die
    for _ in range(10):
        if not is_running(pid):
            break
        time.sleep(0.5)

    if not is_running(pid):
        print("Bot stopped.")
        os.remove(PID_FILE)
    else:
        print("Bot did not stop cleanly — you may need to kill it manually.")


def cmd_status():
    """Print whether the bot is currently running."""
    pid = read_pid()
    if pid and is_running(pid):
        print(f"Bot is RUNNING (PID {pid}).")
    else:
        print("Bot is NOT running.")
        if pid:
            # Stale PID file — clean it up
            os.remove(PID_FILE)


def cmd_log():
    """Tail the live bot log until Ctrl+C."""
    if not os.path.exists(LOG_FILE):
        print(f"Log file not found: {LOG_FILE}")
        sys.exit(1)

    print(f"Watching {LOG_FILE} — Ctrl+C to stop.\n")
    print("=" * 60)

    try:
        with open(LOG_FILE, 'r', encoding='utf-8', errors='replace') as f:
            # Seek to the end so we only show new lines
            f.seek(0, 2)
            while True:
                line = f.readline()
                if line:
                    print(line, end='', flush=True)
                else:
                    time.sleep(0.1)
    except KeyboardInterrupt:
        print()


# =============================================================================
# Entry Point
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='NeXusMUDBOT local process manager.'
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--stop',   action='store_true', help='Stop the running bot')
    group.add_argument('--status', action='store_true', help='Show whether the bot is running')
    group.add_argument('--log',    action='store_true', help='Tail the live log (Ctrl+C to stop)')
    args = parser.parse_args()

    if args.stop:
        cmd_stop()
    elif args.status:
        cmd_status()
    elif args.log:
        cmd_log()
    else:
        cmd_start()


if __name__ == '__main__':
    main()
