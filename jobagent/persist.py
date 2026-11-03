"""Keep the SQLite database in a private Hugging Face dataset repo.

Free Hugging Face Spaces have no persistent disk, so on startup we restore the last
snapshot and then upload a fresh one whenever the database changes. Enabled only when
HF_TOKEN and HF_DATA_REPO are set; elsewhere (VPS, local) this module does nothing.
"""
from __future__ import annotations

import logging
import os
import sqlite3
import tempfile
import threading
from pathlib import Path

from .config import DATA_DIR

log = logging.getLogger(__name__)
DB_FILE = "jobagent.db"
_lock = threading.Lock()
_last_synced_mtime: float | None = None


def enabled() -> bool:
    return bool(os.environ.get("HF_TOKEN") and os.environ.get("HF_DATA_REPO"))


def _api():
    from huggingface_hub import HfApi

    return HfApi(token=os.environ["HF_TOKEN"])


def restore() -> None:
    global _last_synced_mtime
    if not enabled():
        return
    from huggingface_hub import hf_hub_download
    from huggingface_hub.utils import EntryNotFoundError, RepositoryNotFoundError

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        path = hf_hub_download(os.environ["HF_DATA_REPO"], DB_FILE, repo_type="dataset",
                               token=os.environ["HF_TOKEN"], local_dir=str(DATA_DIR))
        _last_synced_mtime = Path(path).stat().st_mtime
        log.info("Restored database from %s", os.environ["HF_DATA_REPO"])
    except (EntryNotFoundError, RepositoryNotFoundError):
        log.info("No database snapshot yet; starting fresh")


def sync(force: bool = False) -> None:
    """Upload a consistent snapshot if the database changed since the last upload."""
    global _last_synced_mtime
    db = DATA_DIR / DB_FILE
    if not enabled() or not db.exists():
        return
    with _lock:
        mtime = db.stat().st_mtime
        if not force and mtime == _last_synced_mtime:
            return
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / DB_FILE
            src, dst = sqlite3.connect(db), sqlite3.connect(snap)
            try:
                src.backup(dst)  # safe while the app is writing
            finally:
                src.close()
                dst.close()
            _api().upload_file(path_or_fileobj=str(snap), path_in_repo=DB_FILE,
                               repo_id=os.environ["HF_DATA_REPO"], repo_type="dataset",
                               commit_message="sync database")
        _last_synced_mtime = mtime
        log.info("Database synced to %s", os.environ["HF_DATA_REPO"])


def safe_sync() -> None:
    try:
        sync()
    except Exception as e:
        log.warning("database sync failed: %s", e)
