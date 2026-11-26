"""Summarise a Caddy JSON access log: who is visiting, from where, and what they ask for.

    make access-report ENV=prod        # (or dev) streams the log from the server into this script

Reads JSON lines on stdin. Prints one row per client IP (requests, first/last seen in IST, reverse DNS,
browser, what it looked at) and labels each as scanner / bot / person, using the same scanner and bot
rules as the site's analytics. Static files are ignored so a page load counts once.
"""
from __future__ import annotations

import json
import socket
import sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from jobagent.analytics import BOT_RE, PROBE_RE  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


def rdns(ip: str) -> str:
    try:
        return socket.gethostbyaddr(ip)[0]
    except OSError:
        return "-"


def main() -> None:
    clients: dict[str, dict] = defaultdict(lambda: {"n": 0, "paths": Counter(), "uas": Counter(), "refs": Counter(),
                                                    "first": None, "last": None, "probe": False})
    for line in sys.stdin:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        req = e.get("request") or {}
        path = (req.get("uri") or "/").split("?")[0]
        if path.startswith("/static/") or path in ("/favicon.ico", "/healthz"):
            continue
        ip = req.get("client_ip") or req.get("remote_ip") or "?"
        headers = req.get("headers") or {}
        c = clients[ip]
        c["n"] += 1
        c["paths"][path] += 1
        c["uas"][(headers.get("User-Agent") or ["(none)"])[0]] += 1
        for ref in headers.get("Referer") or []:
            c["refs"][ref.split("?")[0]] += 1
        c["probe"] |= bool(PROBE_RE.search(path))
        ts = datetime.fromtimestamp(e.get("ts", 0), IST)
        c["first"] = min(c["first"] or ts, ts)
        c["last"] = max(c["last"] or ts, ts)

    if not clients:
        print("No requests logged yet.")
        return
    with ThreadPoolExecutor(16) as pool:
        names = dict(zip(clients, pool.map(rdns, clients), strict=True))

    def label(c: dict) -> str:
        ua = c["uas"].most_common(1)[0][0]
        if c["probe"]:
            return "scanner"
        if ua == "(none)" or BOT_RE.search(ua):
            return "bot"
        return "person?"

    kinds = Counter(label(c) for c in clients.values())
    print(f"{len(clients)} client IPs: " + ", ".join(f"{v} {k}" for k, v in kinds.most_common()) + "\n")
    for ip, c in sorted(clients.items(), key=lambda kv: (label(kv[1]) != "person?", -kv[1]["n"])):
        print(f"[{label(c)}] {ip}  ({names[ip]})  {c['n']} requests  "
              f"{c['first']:%d %b %H:%M} → {c['last']:%d %b %H:%M} IST")
        for ua, _ in c["uas"].most_common(2):
            print(f"    browser: {ua[:150]}")
        print("    pages:   " + ", ".join(f"{p} ×{n}" if n > 1 else p for p, n in c["paths"].most_common(8)))
        if c["refs"]:
            print("    came from: " + ", ".join(r for r, _ in c["refs"].most_common(3)))
    print()


if __name__ == "__main__":
    main()
