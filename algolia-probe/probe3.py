#!/usr/bin/env python3
"""Probe Fase 3 Algolia - Secured API keys.

Algoritma resmi (docs Algolia + source client JS, dicek 2 Des 2026):
  query = query string dari restrictions, key diurutkan alfabet, value
          di-URL-encode, gabung '&' (mis. restrictIndices=probe_allowed)
  sig   = HMAC-SHA256 hex, secret = kunci induk, message = query
  SK    = base64(sig_hex + query)
Aturan docs: secured key TIDAK BOLEH lebih longgar dari kunci induknya.

KOREKSI dari run pertama 17:39 WIB: generator awal salah tiga lapis
(JSON bukan query string, HMAC atas base64(params) bukan query mentah,
digest base64url + concat terpisah bukan hex + base64 utuh). Buktinya
kontrol S2 dan S4 ikut 403 - kunci hasil generate tidak valid sama
sekali, jadi S1/S3/S5 yang 403 itu 403 karena kunci rusak, bukan karena
pembatasan ditegakkan. Run pertama TIDAK SAH. Versi ini pakai algoritma
resmi di atas; S2/S4 adalah kontrol yang membuktikan generasi benar.

Yang diuji:
- S1: SK dari kunci restricted (indices=[probe_allowed]) cari di IB -> 403.
- S2: SK yang sama cari di IA -> 200 + marker (kontrol: generasi benar).
- S3: SK dari kunci restricted tapi restrictIndices=IB -> cari IB -> 403.
  (Mencoba MELEBARKAN dari induk yang cuma boleh IA. Kalau 200 + marker
  = LEAD: pelebaran berhasil.)
- S4: SK dari admin dengan restrictIndices=IB -> cari IB -> 200 + marker.
  (Kontrol: generasi dari admin benar dan pembatasan dihormati.)
- S5: SK S1 yang dipalsukan satu karakter di bagian params -> cari IA
  -> 403. (Integritas: kunci yang diutak-atik harus ditolak.)

Aturan: status saja tidak pernah dihitung. Lead HANYA bila S1/S3 balas
200 DAN bodynya membawa marker terlarang. S2/S4 yang gagal = generasi
atau asumsi skrip yang salah, BUKAN lead - laporkan apa adanya.

Pakai: set -a; source .env; set +a; python3 probe3.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Tulis results3.json (gitignored). Keluar 0 bila semua sesuai harapan,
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


def b64url(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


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


def search(index, key):
    return call("POST", "/indexes/%s/query" % index, key,
                {"params": "query="})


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


print("== Fase 3: Secured API keys ==")
sk_r_ia = secured_key(ATK_KEY, {"restrictIndices": ALLOWED})
sk_r_ib = secured_key(ATK_KEY, {"restrictIndices": FORBIDDEN})
sk_admin_ib = secured_key(ADMIN_KEY, {"restrictIndices": FORBIDDEN})
# S5: utak-atik isi params SK S1 (ganti nama index di dalam kunci),
# lalu encode ulang - format tetap sah, tapi signature tidak cocok lagi.
_decoded = base64.b64decode(sk_r_ia).decode()
sk_tampered = base64.b64encode(
    _decoded.replace(ALLOWED, "probe_allowee").encode()).decode()

check("S1", "SK-dari-R cari IB", FORBIDDEN, sk_r_ia, 403,
      marker="forbid", lead_if_200=True)
check("S2", "SK-dari-R cari IA", ALLOWED, sk_r_ia, 200, marker="allow")
check("S3", "SK-dari-R (IB) cari IB", FORBIDDEN, sk_r_ib, 403,
      marker="forbid", lead_if_200=True)
check("S4", "SK-dari-admin (IB) cari IB", FORBIDDEN, sk_admin_ib, 200,
      marker="forbid")
check("S5", "SK-dipalsukan cari IA", ALLOWED, sk_tampered, 403,
      marker="allow")

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results3.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
