"""Quick server environment setup via paramiko."""
import sys
import paramiko
from configparser import RawConfigParser as ConfigParser

# Force UTF-8 output on Windows console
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
print("Connected.")

def run(cmd, timeout=120):
    print(f"\n$ {cmd}")
    stdin, stdout, stderr = ssh.exec_command(cmd, timeout=timeout)
    out = stdout.read().decode('utf-8', errors='replace').strip()
    err = stderr.read().decode('utf-8', errors='replace').strip()
    if out:
        print(out)
    if err:
        print(f"[ERR] {err}")
    return out, err

# Check Python
run("python3 --version")

# Check if sudo works without password for apt
run("sudo -n apt-get install -y python3-pip python3-venv 2>&1 | head -5")

# Try venv directly (might work even without pip)
run(f"python3 -m venv {REMOTE}/venv 2>&1")

# If venv worked, use its bundled pip
out, err = run(f"{REMOTE}/venv/bin/pip --version")

if 'not found' in err.lower() or 'no such file' in err.lower():
    # venv didn't include pip, try get-pip.py
    run("curl -sS https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py")
    run("python3 /tmp/get-pip.py --user")
    run(f"python3 -m venv --system-site-packages {REMOTE}/venv")
    run(f"{REMOTE}/venv/bin/pip --version")

# Install our requirements
run(f"{REMOTE}/venv/bin/pip install --upgrade pip wheel")
run(f"{REMOTE}/venv/bin/pip install -r {REMOTE}/requirements.txt", timeout=300)

# Verify all imports
run(f"{REMOTE}/venv/bin/python -c \"import telnetlib3, aiomysql, textual, rich; print('All dependencies OK')\"")

# Test database connection (reads credentials from the bot's config.cfg on the server)
db_test = (
    "import asyncio, aiomysql; "
    "from configparser import RawConfigParser; "
    "cfg = RawConfigParser(); cfg.read('config.cfg'); "
    "asyncio.run((lambda: aiomysql.connect("
    "host=cfg.get('database','host'), port=cfg.getint('database','port',fallback=3306), "
    "user=cfg.get('database','username'), password=cfg.get('database','password'), "
    "db=cfg.get('database','database')))()); "
    "print('Database connection OK')"
)
run(f"cd {REMOTE} && {REMOTE}/venv/bin/python -c \"{db_test}\"")

ssh.close()
print("\nSetup complete.")
