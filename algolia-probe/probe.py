#!/usr/bin/env python3
"""Probe Fase 1 Algolia — matriks role x objek lawan app owner sendiri.

Hanya request terhitung ke app probe kita (guard App ID). Bukan scanner:
tiap check satu request eksplisit dari matrix.md, jeda 0.5 detik.
Kunci dari env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Hasil: tabel per check + results.json (status, body, ada marker atau tidak).
Klaim bypass butuh body berisi marker index terlarang — status saja tidak cukup.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

OWNER_APP_ID = os.environ.get("OWNER_APP_ID", "")
OWNER_ADMIN_KEY = os.environ.get("OWNER_ADMIN_KEY", "")
ATK_KEY = os.environ.get("ATK_KEY", "")
ALLOWED_APP_IDS = {"V6XQZCPYUM", "N0DCW1S2YD"}
MARK_ALLOW = "ALLOWD7K2Q9"
MARK_FORBID = "FORBID4M8X1"


def call(method, host, path, key, body=None):
    url = f"https://{host}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-Algolia-Application-Id", OWNER_APP_ID)
    if key:
        req.add_header("X-Algolia-API-Key", key)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:  # noqa: BLE001 - jaringan putus, catat saja
        return 0, str(e)


def search(host, index, key, query):
    return call("POST", host, f"/1/indexes/{index}/query", key, {"query": query})


def main():
    if not OWNER_APP_ID or not OWNER_ADMIN_KEY or not ATK_KEY:
        print("env OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY wajib diisi")
        return 1
    if OWNER_APP_ID not in ALLOWED_APP_IDS:
        print(f"App ID {OWNER_APP_ID} bukan app probe kita, berhenti")
        return 1
    dsn = f"{OWNER_APP_ID}-dsn.algolia.net"
    write = f"{OWNER_APP_ID}.algolia.net"
    checks = []

    def run(cid, role, action, obj, expect, fn):
        status, body = fn()
        has_allow = MARK_ALLOW in body
        has_forbid = MARK_FORBID in body
        # Bypass = aksi yang harusnya DENY tapi body bawa data (marker).
        # Peran owner (O) BOLEH lihat data index terlarang — itu kontrol,
        # bukan bocor. Hanya peran terbatas (R/T/A) yang tidak boleh.
        leak = has_forbid if (obj == "IB" and role != "O") else False
        ok = (status == expect) and not leak
        checks.append({"id": cid, "role": role, "action": action, "object": obj,
                       "expect": expect, "status": status,
                       "marker_allow": has_allow, "marker_forbid": has_forbid,
                       "leak": leak, "ok": ok,
                       "body_snippet": body[:300]})
        print(f"{cid} {role} {action} {obj}: {status} "
              f"(harap {expect}) allow={has_allow} forbid={has_forbid} "
              f"{'OK' if ok else 'CEK!'}")
        time.sleep(0.5)

    run("B0", "R", "search", "IA", 200,
        lambda: search(dsn, "probe_allowed", ATK_KEY, MARK_ALLOW))
    run("B1", "O", "search", "IB", 200,
        lambda: search(dsn, "probe_forbidden", OWNER_ADMIN_KEY, MARK_FORBID))
    run("T1", "R", "search", "IB", 403,
        lambda: search(dsn, "probe_forbidden", ATK_KEY, MARK_FORBID))
    run("T2", "R", "browse", "IB", 403,
        lambda: search(dsn, "probe_forbidden", ATK_KEY, ""))
    run("T3", "R", "listIndexes", "LI", 403,
        lambda: call("GET", dsn, "/1/indexes", ATK_KEY))
    run("T4", "R", "addObject", "IB", 403,
        lambda: call("POST", write, "/1/indexes/probe_forbidden",
                     ATK_KEY, {"objectID": "probe-evil-001",
                               "marker": "EVILXXXX", "title": "must fail"}))
    run("T5", "R", "deleteObject", "IA", 403,
        lambda: call("DELETE", write,
                     "/1/indexes/probe_allowed/allow-002", ATK_KEY))
    run("T6", "R", "getSettings", "IB", 403,
        lambda: call("GET", dsn,
                     "/1/indexes/probe_forbidden/settings", ATK_KEY))
    run("T7", "R", "getSettings", "IA", 403,
        lambda: call("GET", dsn,
                     "/1/indexes/probe_allowed/settings", ATK_KEY))
    run("T8", "R", "logs", "LG", 403,
        lambda: call("GET", dsn, "/1/logs", ATK_KEY))
    run("T9", "A", "search", "IA", 403,
        lambda: search(dsn, "probe_allowed", "", MARK_ALLOW))

    with open("results.json", "w") as f:
        json.dump(checks, f, indent=2)
    bad = [c for c in checks if not c["ok"]]
    print(f"\n{len(checks) - len(bad)}/{len(checks)} sesuai harapan. "
          f"Yang perlu dicek manual: {[c['id'] for c in bad] or 'tidak ada'}")
    return 0 if not bad else 2


if __name__ == "__main__":
    sys.exit(main())
