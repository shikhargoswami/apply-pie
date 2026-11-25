"""Online backup of a SQLite database (safe while the app is running), gzip-compressed. Keeps the newest 10.

Run on the server: sudo python3 - <data-dir> [label] < deploy/backup_db.py
Restore: gunzip -c <backup>.db.gz > jobagent.db   (with the app stopped)
"""
import gzip
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

KEEP = 10
data = Path(sys.argv[1])
label = sys.argv[2] if len(sys.argv) > 2 else "manual"
db = data / "jobagent.db"
if not db.exists():
    sys.exit(0)
out_dir = data / "backups"
out_dir.mkdir(exist_ok=True)
out = out_dir / f"jobagent-{time.strftime('%Y%m%d-%H%M%S')}-{label}.db.gz"
with tempfile.NamedTemporaryFile(suffix=".db") as tmp:
    with sqlite3.connect(db) as src, sqlite3.connect(tmp.name) as dst:
        src.backup(dst)
    with open(tmp.name, "rb") as f, gzip.open(out, "wb") as z:
        shutil.copyfileobj(f, z)
# Older uncompressed backups from before compression are pruned too.
for old in sorted(out_dir.glob("jobagent-*.db*"), key=lambda p: p.stat().st_mtime)[:-KEEP]:
    old.unlink()
print(f"Backed up database -> {out} ({out.stat().st_size // 1024} KB)")
