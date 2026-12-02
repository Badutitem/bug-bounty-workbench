#!/usr/bin/env python3
"""Probe Fase 10 Algolia - apakah `filters` di secured key ditegakkan
kalau induknya kunci ADMIN?

Fase 9 membuktikan validUntil dilewati buat SK dari admin. Kalau
filters JUGA dilewati, dampaknya bukan lagi "baca data sendiri lebih
lama" tapi baca data user lain - kelas kebocoran antar user.

Setup (admin): attributesForFaceting=["filterOnly(owner)"] di IA,
tambah filter-001 (owner=user_42, marker FILT42MARK) dan filter-002
(owner=user_99, marker FILT99MARK), tunggu task.
- F4 (GERBANG, jalan dulu): O cari IA filters=owner:user_42 -> 200,
  FILT42 HARUS ada, FILT99 TIDAK BOLEH ada. Gerbang gagal = tes
  dibatalkan, cleanup, keluar 3.
- F1: SK-admin, filters=owner:user_42, validUntil 1 jam lagi -> cari IA.
  Harap 200 + FILT42, TANPA FILT99. FILT99 kelihatan = LEAD.
- F2: SK-R, filters=owner:user_42, validUntil 1 jam lagi -> cari IA.
  Kontrol: harap 200 + FILT42, TANPA FILT99.
- F3: SK-admin, filters=owner:user_42, validUntil 1 jam LALU -> cari IA.
  Harap ditolak (400/403) atau 200 + FILT42 saja. FILT99 kelihatan =
  LEAD (filter + expiry sama-sama dilewati).
Cleanup (admin): hapus filter-001/filter-002, kembalikan
attributesForFaceting=[].

Pakai: set -a; source .env; set +a; python3 probe10.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Tulis results10.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual, 3 bila gerbang gagal.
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
MARK_42 = "FILT42MARK"
MARK_99 = "FILT99MARK"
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


def wait_task(index, task_id, tries=60):
    last = "?"
    for _ in range(tries):
        status, text = call("GET", "/indexes/%s/task/%s" % (index, task_id),
                            ADMIN_KEY)
        try:
            last = json.loads(text).get("status", "?")
            if last == "published":
                return True
        except Exception:
            pass
        time.sleep(1)
    print("task %s tidak published sesudah %ds, status terakhir: %s"
          % (task_id, tries, last))
    return False


def task_id_of(text):
    try:
        return json.loads(text).get("taskID")
    except Exception:
        return None


def cleanup():
    for oid in ("filter-001", "filter-002"):
        status, _ = call("DELETE", "/indexes/%s/%s" % (ALLOWED, oid),
                         ADMIN_KEY)
        print("hapus %s: %s" % (oid, status))
    status, _ = call("PUT", "/indexes/%s/settings" % ALLOWED, ADMIN_KEY,
                     {"attributesForFaceting": []})
    print("kembalikan settings: %s" % status)


print("== Fase 10: filters di SK-admin (setup admin) ==")
status, text = call("PUT", "/indexes/%s/settings" % ALLOWED, ADMIN_KEY,
                    {"attributesForFaceting": ["filterOnly(owner)"]})
print("set settings: %s" % status)
tid = task_id_of(text)
if tid:
    print("tunggu task settings: %s" % wait_task(ALLOWED, tid))
for oid, owner, mark in (("filter-001", "user_42", MARK_42),
                         ("filter-002", "user_99", MARK_99)):
    status, text = call("POST", "/indexes/%s" % ALLOWED, ADMIN_KEY,
                        {"objectID": oid, "title": "dummy",
                         "owner": owner, "marker": mark})
    print("tambah %s: %s" % (oid, status))
    tid = task_id_of(text)
    if tid:
        print("tunggu task record: %s" % wait_task(ALLOWED, tid))

# GERBANG: filter owner:user_42 dari kunci admin harus kembalikan
# record user_42 saja, bukan user_99.
_, gate_text = call("POST", "/indexes/%s/query" % ALLOWED, ADMIN_KEY,
                    {"params": "query=&filters=owner:user_42"})
if MARK_42 not in gate_text or MARK_99 in gate_text:
    print("SETUP GAGAL: gerbang filter tidak lolos, tes dibatalkan")
    cleanup()
    sys.exit(3)
print("gerbang lolos: filter owner:user_42 kembalikan user_42 saja")

CHECKS = []


def check(cid, desc, key, expect, want42, want99, show_body=False):
    status, text = call("POST", "/indexes/%s/query" % ALLOWED, key,
                        {"params": "query="})
    has42 = MARK_42 in text
    has99 = MARK_99 in text
    lead = has99 and want99 is False
    ok = (status == expect) and (has42 == want42) and \
        (has99 == want99) and not lead
    extra = {}
    if show_body:
        try:
            extra["pesan_server"] = json.loads(text).get("message")
        except Exception:
            extra["pesan_server"] = text[:200]
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "m42": has42, "m99": has99,
                   "lead": lead, "ok": ok, "extra": extra,
                   "body_snip": text[:200]})
    print("%s %-34s %s (harap %s) m42=%s m99=%s lead=%s %s %s" % (
        cid, desc, status, expect, has42, has99, lead, extra,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 10: tes secured key berfilter ==")
now = int(time.time())
past = now - 3600
future = now + 3600
sk_a_filt = secured_key(ADMIN_KEY, {"restrictIndices": ALLOWED,
                                    "filters": "owner:user_42",
                                    "validUntil": future})
sk_r_filt = secured_key(ATK_KEY, {"restrictIndices": ALLOWED,
                                  "filters": "owner:user_42",
                                  "validUntil": future})
sk_a_filt_past = secured_key(ADMIN_KEY, {"restrictIndices": ALLOWED,
                                         "filters": "owner:user_42",
                                         "validUntil": past})

check("F1", "SK-admin filter user_42", sk_a_filt, 200, True, False)
check("F2", "SK-R filter user_42 (kontrol)", sk_r_filt, 200, True, False)
check("F3", "SK-admin filter + kedaluwarsa", sk_a_filt_past, 200, True,
      False, show_body=True)

print("== Fase 10: cleanup admin ==")
cleanup()

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results10.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
