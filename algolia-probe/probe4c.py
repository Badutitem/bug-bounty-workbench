#!/usr/bin/env python3
"""Probe Fase 4c - tindak lanjut F5: kunci restricted bisa LIST A/B tests.

Temuan Fase 4b: R GET /2/abtests di host analytics balas 200 dengan
field abtests/count/total. Sebelum disebut temuan, harus dijawab:
apakah daftarnya berisi data, dan sejauh mana akses R di API ini.

Langkah:
- G0: admin bikin satu A/B test dummy (varian probe_allowed vs
      probe_forbidden, berakhir 9 Des 2026). Ini data kita sendiri.
- G1: R GET /2/abtests -> apakah test dummy kelihatan? (cetak hanya
      jumlah + ya/tidak nama dummy muncul, bukan isi lain).
- G2: R GET /2/abtests/{id} -> status + nama field saja.
- G3: R POST /2/abtests/{id}/stop -> harus 403 (tulis).
- G4: R DELETE /2/abtests/{id} -> harus 403 (tulis).
- G5: R POST /2/abtests (bikin test baru) -> harus 403 (tulis).
- G6: admin hapus test dummy (bersih-bersih).

Vonis: lead HANYA bila R bisa baca isi test (G1/G2) yang menyingkap
index di luar batasnya, atau bisa tulis (G3/G4/G5 200). List kosong
tanpa isi = endpoint longgar tapi tidak ada data yang bocor.

Pakai: set -a; source .env; set +a; python3 probe4c.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY.
Tulis results4c.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

APP_ID = os.environ.get("OWNER_APP_ID", "")
ADMIN_KEY = os.environ.get("OWNER_ADMIN_KEY", "")
ATK_KEY = os.environ.get("ATK_KEY", "")
ALLOWED = os.environ.get("PROBE_ALLOWED_INDEX", "probe_allowed")
FORBIDDEN = os.environ.get("PROBE_FORBIDDEN_INDEX", "probe_forbidden")
BASE = "https://%s-dsn.algolia.net/1" % APP_ID
ANALYTICS = "https://analytics.algolia.com/2"
TEST_NAME = "probe-ab-001"

if not APP_ID or not ADMIN_KEY or not ATK_KEY:
    print("env wajib diisi: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY")
    sys.exit(1)

if APP_ID not in ("V6XQZCPYUM", "N0DCW1S2YD"):
    print("App ID %s bukan app probe yang dikenal, berhenti." % APP_ID)
    sys.exit(1)


def call(method, url, key, body=None):
    req = urllib.request.Request(url,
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


def record(cid, desc, status, expect, extra=None, ok=None):
    if ok is None:
        ok = (status == expect)
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "extra": extra or {}, "ok": ok})
    print("%s %-30s %s (harap %s) %s %s" % (
        cid, desc, status, expect, extra or {},
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 4c: tindak lanjut F5 (A/B tests) ==")
# G0: admin bikin test dummy.
status, text = call("POST", "%s/abtests" % ANALYTICS, ADMIN_KEY, {
    "name": TEST_NAME,
    "variants": [
        {"index": ALLOWED, "trafficPercentage": 50,
         "description": "varian A"},
        {"index": FORBIDDEN, "trafficPercentage": 50,
         "description": "varian B"},
    ],
    "endAt": "2026-12-09T00:00:00.000Z",
})
test_id = None
if status in (200, 201):
    try:
        test_id = json.loads(text).get("abTestID")
    except Exception:
        test_id = None
record("G0", "admin bikin test dummy", status, 201,
       {"abTestID_dapat": bool(test_id)}, ok=status in (200, 201))

if test_id:
    # G1: R list, apakah dummy kelihatan?
    status, text = call("GET", "%s/abtests" % ANALYTICS, ATK_KEY)
    try:
        obj = json.loads(text)
        names = [t.get("name") for t in obj.get("abtests", [])]
        count = obj.get("count")
    except Exception:
        names, count = [], None
    record("G1", "R list abtests", status, 200,
           {"count": count, "dummy_kelihatan": TEST_NAME in names})
    # G2: R baca detail test.
    status, text = call("GET", "%s/abtests/%s" % (ANALYTICS, test_id),
                        ATK_KEY)
    fields = sorted(json.loads(text).keys()) if status == 200 else []
    try:
        fields = sorted(json.loads(text).keys()) if status == 200 else []
    except Exception:
        fields = ["<bukan-json>"]
    record("G2", "R baca detail test", status, 403,
           {"fields": fields})
    # G3/G4: R coba stop dan hapus (harus 403).
    status, _ = call("POST", "%s/abtests/%s/stop" % (ANALYTICS, test_id),
                     ATK_KEY, {})
    record("G3", "R stop test", status, 403)
    status, _ = call("DELETE", "%s/abtests/%s" % (ANALYTICS, test_id),
                     ATK_KEY)
    record("G4", "R hapus test", status, 403)
    # G5: R coba bikin test baru (harus 403).
    status, _ = call("POST", "%s/abtests" % ANALYTICS, ATK_KEY, {
        "name": "probe-ab-evil",
        "variants": [{"index": ALLOWED, "trafficPercentage": 100,
                      "description": "x"}],
        "endAt": "2026-12-09T00:00:00.000Z",
    })
    record("G5", "R bikin test baru", status, 403)
    # G6: admin bersih-bersih.
    status, _ = call("DELETE", "%s/abtests/%s" % (ANALYTICS, test_id),
                     ADMIN_KEY)
    record("G6", "admin hapus test dummy", status, 200,
           ok=status in (200, 204, 404))
else:
    print("G0 gagal, test dummy tidak terbentuk - G1-G6 dilewati.")

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results4c.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
