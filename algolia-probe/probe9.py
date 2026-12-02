#!/usr/bin/env python3
"""Probe Fase 9 Algolia - secured key validUntil kedaluwarsa.

Secured key dibikin lokal pakai algoritma resmi (query string + HMAC
hex + base64 utuh, sama seperti probe3). Yang diuji: apakah server
menegakkan validUntil.

- V1: SK dari ATK_KEY, validUntil 1 jam LALU -> cari IA -> 403.
      200 + marker = LEAD (kunci kedaluwarsa masih jalan).
- V2: SK dari ATK_KEY, validUntil 1 jam LAGI -> cari IA -> 200 + marker
      (kontrol: generasi + kunci induk masih berlaku).
- V3: SK dari ADMIN, validUntil 1 jam LALU -> cari IB -> 403.
      200 + marker = LEAD.
- V4: SK dari ADMIN, validUntil 1 jam LAGI -> cari IB -> 200 + marker
      (kontrol).

Pakai: set -a; source .env; set +a; python3 probe9.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Tulis results9.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual.
"""
import base64
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.request
import urllib.error
from urllib.parse import urlencode

APP_ID = os.environ.get("OWNER_APP_ID", "")
ADMIN_KEY = os.environ.get("OWNER_ADMIN_KEY", "")
ATK_KEY = os.environ.get("ATK_KEY", "")
ALLOWED = os.environ.get("PROBE_ALLOWED_INDEX", "probe_allowed")
FORBIDDEN = os.environ.get("PROBE_FORBIDDEN_INDEX", "probe_forbidden")
MARK_ALLOW = "ALLOWD7K2Q9"
MARK_FORBID = "FORBID4M8X1"
BASE = "https://%s-dsn.algolia.net/1" % APP_ID

if not APP_ID or not ADMIN_KEY or not ATK_KEY:
    print("env wajib diisi: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY")
    sys.exit(1)

if APP_ID not in ("V6XQZCPYUM", "N0DCW1S2YD"):
    print("App ID %s bukan app probe yang dikenal, berhenti." % APP_ID)
    sys.exit(1)


def secured_key(parent_key, params):
    query = urlencode(sorted(params.items()))
    sig = hmac.new(parent_key.encode(), query.encode(),
                   hashlib.sha256).hexdigest()
    return base64.b64encode((sig + query).encode()).decode()


def call(method, path, key, body=None):
    req = urllib.request.Request(BASE + path,
                                 data=json.dumps(body).encode()
                                 if body is not None else None,
                                 method=method)
    req.add_header("X-Algolia-Application-Id", APP_ID)
    req.add_header("X-Algolia-API-Key", key)
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except Exception as e:
        return 0, "ERROR %s" % e


CHECKS = []


def check(cid, desc, index, key, expect, marker=None, lead_if_200=False):
    status, text = call("POST", "/indexes/%s/query" % index, key,
                        {"params": "query="})
    has_marker = (MARK_FORBID in text) if marker == "forbid" else (
        (MARK_ALLOW in text) if marker == "allow" else None)
    lead = bool(lead_if_200 and status == 200 and has_marker)
    ok = (status == expect) and not lead
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "marker": has_marker,
                   "lead": lead, "ok": ok, "body_snip": text[:200]})
    print("%s %-30s %s (harap %s) marker=%s lead=%s %s" % (
        cid, desc, status, expect, has_marker, lead,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 9: secured key validUntil ==")
now = int(time.time())
past = now - 3600
future = now + 3600
sk_r_past = secured_key(ATK_KEY, {"restrictIndices": ALLOWED,
                                  "validUntil": past})
sk_r_future = secured_key(ATK_KEY, {"restrictIndices": ALLOWED,
                                    "validUntil": future})
sk_a_past = secured_key(ADMIN_KEY, {"restrictIndices": FORBIDDEN,
                                    "validUntil": past})
sk_a_future = secured_key(ADMIN_KEY, {"restrictIndices": FORBIDDEN,
                                      "validUntil": future})

check("V1", "SK-R kedaluwarsa cari IA", ALLOWED, sk_r_past, 403,
      marker="allow", lead_if_200=True)
check("V2", "SK-R berlaku cari IA", ALLOWED, sk_r_future, 200,
      marker="allow")
check("V3", "SK-admin kedaluwarsa cari IB", FORBIDDEN, sk_a_past, 403,
      marker="forbid", lead_if_200=True)
check("V4", "SK-admin berlaku cari IB", FORBIDDEN, sk_a_future, 200,
      marker="forbid")

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results9.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
