"""Online backup of a SQLite database (safe while the app is running). Keeps the newest 20.

Run on the server: sudo python3 - <data-dir> [label] < deploy/backup_db.py
"""
import sqlite3
import sys
import time
from pathlib import Path

data = Path(sys.argv[1])
label = sys.argv[2] if len(sys.argv) > 2 else "manual"
db = data / "jobagent.db"
if not db.exists():
    sys.exit(0)
out_dir = data / "backups"
out_dir.mkdir(exist_ok=True)
out = out_dir / f"jobagent-{time.strftime('%Y%m%d-%H%M%S')}-{label}.db"
with sqlite3.connect(db) as src, sqlite3.connect(out) as dst:
    src.backup(dst)
for old in sorted(out_dir.glob("jobagent-*.db"))[:-20]:
    old.unlink()
print(f"Backed up database -> {out}")
