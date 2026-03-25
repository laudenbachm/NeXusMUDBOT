"""Stream the live mudbot log from the server."""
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

print("Watching live log — send your telepath now. Ctrl+C to stop.\n")
print("=" * 60)

channel = ssh.get_transport().open_session()
channel.exec_command(f"tail -f {REMOTE}/mudbot.log")

try:
    while True:
        if channel.recv_ready():
            print(channel.recv(4096).decode('utf-8', errors='replace'), end='', flush=True)
        time.sleep(0.05)
except KeyboardInterrupt:
    pass

channel.close()
ssh.close()
