#!/usr/bin/env python3
"""Setup owner untuk probe Algolia: bikin 2 index + data dummy + restricted key.

Jalan sekali dari codespace. Kunci diambil dari env, jangan pernah commit.
    OWNER_APP_ID, OWNER_ADMIN_KEY
Hasil: index probe_allowed + probe_forbidden terisi data dummy, dan satu
restricted key (search saja, indices=[probe_allowed], 24 jam) dicetak SEKALI.
Simpan key itu sebagai ATK_KEY buat probe.py.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

OWNER_APP_ID = os.environ.get("OWNER_APP_ID", "")
OWNER_ADMIN_KEY = os.environ.get("OWNER_ADMIN_KEY", "")
ALLOWED_APP_IDS = {"V6XQZCPYUM", "N0DCW1S2YD"}


def call(method, host, path, key, body=None):
    url = f"https://{host}{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-Algolia-Application-Id", OWNER_APP_ID)
    req.add_header("X-Algolia-API-Key", key)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main():
    if not OWNER_APP_ID or not OWNER_ADMIN_KEY:
        print("env OWNER_APP_ID dan OWNER_ADMIN_KEY wajib diisi")
        return 1
    if OWNER_APP_ID not in ALLOWED_APP_IDS:
        print(f"App ID {OWNER_APP_ID} bukan app probe kita, berhenti")
        return 1
    with open("dummy_data.json") as f:
        data = json.load(f)
    write_host = f"{OWNER_APP_ID}.algolia.net"
    for index in ("probe_allowed", "probe_forbidden"):
        records = data[index]
        status, resp = call("POST", write_host, f"/1/indexes/{index}/batch",
                            OWNER_ADMIN_KEY,
                            {"requests": [{"action": "addObject", "body": r}
                                         for r in records]})
        print(f"isi {index}: {status} {resp}")
        time.sleep(1)
    status, resp = call("POST", write_host, "/1/keys", OWNER_ADMIN_KEY, {
        "acl": ["search"],
        "indices": ["probe_allowed"],
        "validity": 86400,
        "description": "probe-restricted-2026-12-02",
    })
    print(f"buat restricted key: {status} {resp}")
    if status in (200, 201) and "key" in resp:
        print("RESTRICTED KEY (simpan sebagai ATK_KEY, jangan commit):")
        print(resp["key"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
