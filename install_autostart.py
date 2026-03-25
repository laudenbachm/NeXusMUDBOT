"""
Install a crontab @reboot entry so the bot starts automatically after
a server reboot. Safe to run multiple times — won't add duplicates.

Version: 2026.03.22 8:00P
Created with Love <3 by Mark Laudenbach in Iowa USA!
"""
import sys
import paramiko
from configparser import RawConfigParser as ConfigParser

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Load server credentials from server.cfg (never committed — see server.cfg.example)
_cfg = ConfigParser()
if not _cfg.read('server.cfg'):
    print("ERROR: server.cfg not found. Copy server.cfg.example to server.cfg and edit it.")
    sys.exit(1)
HOST   = _cfg.get('server', 'host')
PORT   = _cfg.getint('server', 'port', fallback=22)
USER   = _cfg.get('server', 'user')
PASS   = _cfg.get('server', 'password')
REMOTE = _cfg.get('server', 'remote_path', fallback='/home/youruser/mudbot')

# The cron entry: wait 15s after boot for network, then start the bot in a
# named screen session so it can be attached to later if needed.
CRON_ENTRY = (
    "@reboot sleep 15 && "
    f"screen -dmS mudbot bash -c '"
    f"cd {REMOTE} && "
    f"{REMOTE}/venv/bin/python bot.py --headless "
    f">> {REMOTE}/mudbot.log 2>&1'"
)

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PASS, timeout=15)
print("Connected.")

def run(cmd):
    _, stdout, stderr = ssh.exec_command(cmd, timeout=15)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    return out, err

# Read the current crontab (may be empty / not exist yet)
current, _ = run("crontab -l 2>/dev/null")

if CRON_ENTRY in current:
    print("Autostart entry already installed — nothing to do.")
else:
    # Append the new entry and install
    new_crontab = current.rstrip() + "\n" + CRON_ENTRY + "\n"
    # Feed the new crontab via stdin
    _, stdout, stderr = ssh.exec_command("crontab -")
    stdout.channel.sendall(new_crontab.encode())
    stdout.channel.shutdown_write()
    stdout.read()  # wait for completion

    # Verify it was installed
    installed, _ = run("crontab -l")
    if CRON_ENTRY in installed:
        print("Autostart installed successfully.")
        print(f"Entry: {CRON_ENTRY}")
    else:
        print("ERROR: Entry not found after install. Current crontab:")
        print(installed)

ssh.close()
