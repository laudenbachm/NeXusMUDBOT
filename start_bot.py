"""
Kill any running bot instances, upload latest files, and start the bot
in a persistent background screen session on the server.
"""
import sys
import time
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

FILES_TO_UPLOAD = [
    ('core/database.py', f'{REMOTE}/core/database.py'),
]

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PASS, timeout=15)
print("Connected.")

def run(cmd, timeout=30):
    _, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    if out:
        print(out)
    if err and 'warning' not in err.lower():
        print(f"[ERR] {err}")
    return out

# Upload latest files
sftp = ssh.open_sftp()
for local, remote in FILES_TO_UPLOAD:
    sftp.put(local.replace('/', '\\'), remote)
    print(f"Uploaded {local}")
sftp.close()

# Kill any existing bot processes
run("pkill -f 'bot.py' 2>/dev/null || true")
time.sleep(1)

# Clear the old log so we have a clean view
run(f"cp {REMOTE}/mudbot.log {REMOTE}/mudbot.log.bak 2>/dev/null; > {REMOTE}/mudbot.log")

# Start the bot in a background screen session named 'mudbot'
run("screen -S mudbot -X quit 2>/dev/null; true")  # kill old screen if exists
time.sleep(0.5)
run(
    f"screen -dmS mudbot bash -c '"
    f"cd {REMOTE} && "
    f"{REMOTE}/venv/bin/python bot.py --headless "
    f">> {REMOTE}/mudbot.log 2>&1'"
)
time.sleep(3)

# Verify it started
out = run("screen -ls")
if 'mudbot' in out:
    print("\nBot is running in screen session 'mudbot'.")
else:
    print("\nWARNING: screen session not found — checking process list...")
    run("pgrep -a python")

print(f"\nTailing live log (Ctrl+C to stop watching):")
print("=" * 60)

# Stream the log for 10 seconds to confirm clean startup
channel = ssh.get_transport().open_session()
channel.exec_command(f"tail -f {REMOTE}/mudbot.log")
start = time.time()
while time.time() - start < 12:
    if channel.recv_ready():
        print(channel.recv(4096).decode('utf-8', errors='replace'), end='', flush=True)
    time.sleep(0.1)

channel.close()
print("\n" + "=" * 60)
print("\nBot is running. Ready for live command test.")
print("Log location on server: /home/mb1/mudbot/mudbot.log")
print("To watch live:  ssh -p 728 mb1@mb1.bbsgames.com  then:  tail -f /home/mb1/mudbot/mudbot.log")

ssh.close()
