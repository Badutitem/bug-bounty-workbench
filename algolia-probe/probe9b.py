#!/usr/bin/env python3
"""Probe Fase 9b - tindak lanjut V3: secured key admin kedaluwarsa
tetap jalan (200 + marker), sementara yang dari kunci restricted
ditolak 400. Lead ini BELUM terverifikasi - butuh isolasi.

Yang diuji (timestamp baru di tiap jalan, bukan dari run lama):
- W1: SK-admin, restrictIndices=IA, validUntil 1 jam lalu -> cari IA.
- W2: SK-admin, tanpa restrictIndices, validUntil 1 jam lalu -> cari IA.
- W3: SK-admin, restrictIndices=IB, validUntil 2020-01-01 -> cari IB.
- W4: SK-R, restrictIndices=IA, validUntil 2020-01-01 -> cari IA.
- W5: SK-R, restrictIndices=IA, validUntil 1 jam lagi -> cari IA
      (kontrol: generasi + induk masih berlaku).
- W6: SK-R, restrictIndices=IA, validUntil 1 jam lalu -> cari IA,
      cetak pesan error server (bukan kunci) buat bedakan 400 ini
      dengan penolakan kedaluwarsa biasa.

Vonis: lead V3 terkonfirmasi HANYA bila W1/W2/W3 balas 200 + marker
dengan timestamp baru, SEMENTARA W4/W6 ditolak. Kalau W1/W2/W3
ditolak, V3 kemarin kemungkinan artefak (mis. jam server atau
parameter) dan lead GUGUR.

Pakai: set -a; source .env; set +a; python3 probe9b.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Tulis results9b.json (gitignored). Keluar 0 bila semua sesuai harapan,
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


def check(cid, desc, index, key, expect, marker=None, show_body=False):
    status, text = call("POST", "/indexes/%s/query" % index, key,
                        {"params": "query="})
    has_marker = (MARK_FORBID in text) if marker == "forbid" else (
        (MARK_ALLOW in text) if marker == "allow" else None)
    ok = (status == expect)
    extra = {}
    if show_body:
        try:
            extra["pesan_server"] = json.loads(text).get("message")
        except Exception:
            extra["pesan_server"] = text[:200]
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "marker": has_marker,
                   "ok": ok, "extra": extra, "body_snip": text[:200]})
    print("%s %-34s %s (harap %s) marker=%s %s %s" % (
        cid, desc, status, expect, has_marker, extra,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 9b: isolasi V3 (timestamp baru) ==")
now = int(time.time())
past = now - 3600
future = now + 3600
far_past = 1577836800  # 2020-01-01

sk_a_ia_past = secured_key(ADMIN_KEY, {"restrictIndices": ALLOWED,
                                       "validUntil": past})
sk_a_norestrict_past = secured_key(ADMIN_KEY, {"validUntil": past})
sk_a_ib_farpast = secured_key(ADMIN_KEY, {"restrictIndices": FORBIDDEN,
                                          "validUntil": far_past})
sk_r_ia_farpast = secured_key(ATK_KEY, {"restrictIndices": ALLOWED,
                                        "validUntil": far_past})
sk_r_ia_future = secured_key(ATK_KEY, {"restrictIndices": ALLOWED,
                                       "validUntil": future})
sk_r_ia_past = secured_key(ATK_KEY, {"restrictIndices": ALLOWED,
                                     "validUntil": past})

# Harapan di sini = perilaku aman (kedaluwarsa ditolak). 200 + marker
# pada W1/W2/W3 = V3 terkonfirmasi. W4/W6 = pembanding restricted.
check("W1", "SK-admin (IA) kedaluwarsa", ALLOWED, sk_a_ia_past, 403,
      marker="allow")
check("W2", "SK-admin (tanpa batas) kedaluwarsa", ALLOWED,
      sk_a_norestrict_past, 403, marker="allow")
check("W3", "SK-admin (IB) kedaluwarsa 2020", FORBIDDEN, sk_a_ib_farpast,
      403, marker="forbid")
check("W4", "SK-R (IA) kedaluwarsa 2020", ALLOWED, sk_r_ia_farpast, 403,
      marker="allow")
check("W5", "SK-R (IA) berlaku (kontrol)", ALLOWED, sk_r_ia_future, 200,
      marker="allow")
check("W6", "SK-R (IA) kedaluwarsa + pesan", ALLOWED, sk_r_ia_past, 403,
      marker="allow", show_body=True)

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results9b.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
