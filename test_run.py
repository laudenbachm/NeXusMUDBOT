"""
Run the bot headless for 60 seconds and capture what comes back.
Used to verify login sequence and DB tables are created correctly.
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

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PASS, timeout=15)
print("Connected to server. Starting bot for 60 seconds...\n")
print("=" * 60)

# Run bot headless, stream output live, kill after 60s
channel = ssh.get_transport().open_session()
channel.exec_command(
    f'cd {REMOTE} && '
    f'timeout 60 {REMOTE}/venv/bin/python bot.py --headless 2>&1'
)

start = time.time()
while time.time() - start < 65:
    if channel.recv_ready():
        data = channel.recv(4096).decode('utf-8', errors='replace')
        print(data, end='', flush=True)
    if channel.exit_status_ready():
        break
    time.sleep(0.1)

print("\n" + "=" * 60)
print("Test run complete. Checking log file tail...")

_, stdout, _ = ssh.exec_command(f'tail -30 {REMOTE}/mudbot.log 2>/dev/null || echo "No log file yet"')
print(stdout.read().decode('utf-8', errors='replace'))

ssh.close()
