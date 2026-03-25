"""Upload specific files to the server."""
import sys
import paramiko
from configparser import RawConfigParser as ConfigParser

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Load server credentials from server.cfg (never committed — see server.cfg.example)
_cfg = ConfigParser()
if not _cfg.read('server.cfg'):
    print("ERROR: server.cfg not found. Copy server.cfg.example to server.cfg and edit it.")
    sys.exit(1)
HOST        = _cfg.get('server', 'host')
PORT        = _cfg.getint('server', 'port', fallback=22)
USER        = _cfg.get('server', 'user')
PASS        = _cfg.get('server', 'password')
REMOTE_BASE = _cfg.get('server', 'remote_path', fallback='/home/youruser/mudbot')

files = sys.argv[1:]  # e.g. "core/connection.py config.cfg"

ssh = paramiko.SSHClient()
ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
ssh.connect(HOST, port=PORT, username=USER, password=PASS, timeout=15)
sftp = ssh.open_sftp()

for f in files:
    remote = f'{REMOTE_BASE}/{f}'
    sftp.put(f.replace('/', '\\'), remote)
    print(f'Uploaded {f} -> {remote}')

sftp.close()
ssh.close()
