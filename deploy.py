"""
MUDBot Deploy Script
Uploads all bot files to the server and installs dependencies.
Run this from D:\MUDBOT on Windows.

Version: 2026.03.22 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""

import os
import sys
import paramiko
from configparser import RawConfigParser as ConfigParser

# Load server credentials from server.cfg (never committed — see server.cfg.example)
_cfg = ConfigParser()
if not _cfg.read('server.cfg'):
    print("ERROR: server.cfg not found. Copy server.cfg.example to server.cfg and edit it.")
    sys.exit(1)
HOST       = _cfg.get('server', 'host')
PORT       = _cfg.getint('server', 'port', fallback=22)
USER       = _cfg.get('server', 'user')
PASSWORD   = _cfg.get('server', 'password')
REMOTE_DIR = _cfg.get('server', 'remote_path', fallback='/home/youruser/mudbot')

# Local source directory (where this script lives)
LOCAL_DIR = os.path.dirname(os.path.abspath(__file__))

# All files to upload, preserving subdirectory structure
FILES = [
    'bot.py',
    'requirements.txt',
    'config.cfg',
    'core/__init__.py',
    'core/parser.py',
    'core/login.py',
    'core/database.py',
    'core/connection.py',
    'commands/__init__.py',
    'commands/registry.py',
    'commands/alignment.py',
    'commands/info.py',
    'ui/__init__.py',
    'ui/tui.py',
]


def run(ssh, cmd):
    """Run a command on the remote server and print its output."""
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = ssh.exec_command(cmd)
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    if out:
        print(out)
    if err:
        print(f"[stderr] {err}")
    return out


def main():
    print(f"Connecting to {HOST}:{PORT} as {USER}...")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, port=PORT, username=USER, password=PASSWORD, timeout=15)
    print("Connected.")

    sftp = ssh.open_sftp()

    # Create remote directory structure
    for d in [REMOTE_DIR, f"{REMOTE_DIR}/core", f"{REMOTE_DIR}/commands", f"{REMOTE_DIR}/ui"]:
        run(ssh, f"mkdir -p {d}")

    # Upload each file
    for rel_path in FILES:
        local_path  = os.path.join(LOCAL_DIR, rel_path.replace('/', os.sep))
        remote_path = f"{REMOTE_DIR}/{rel_path}"
        print(f"Uploading {rel_path} ...")
        sftp.put(local_path, remote_path)

    sftp.close()
    print("\nAll files uploaded.")

    # Install Python dependencies
    run(ssh, f"cd {REMOTE_DIR} && python3 -m pip install --user -r requirements.txt")

    # Quick sanity check
    run(ssh, f"cd {REMOTE_DIR} && python3 -c \"import telnetlib3, aiomysql, textual, rich; print('All dependencies OK')\"")

    print("\nDeploy complete. Run the bot with:")
    print(f"  ssh -p {PORT} {USER}@{HOST}")
    print(f"  cd {REMOTE_DIR}")
    print(f"  python3 bot.py --headless")

    ssh.close()


if __name__ == '__main__':
    main()
