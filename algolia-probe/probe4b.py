#!/usr/bin/env python3
"""Probe Fase 4b - tindak lanjut K2 (kunci restricted bisa baca detail kunci).

Temuan Fase 4: R GET /1/keys/{atk} balas 200. Sebelum disebut temuan,
harus dijawab: APA isi bodynya, dan APAKAH berlaku lintas kunci.

Aturan keras skrip ini: TIDAK ADA nilai kunci yang dicetak. Output hanya
nama field JSON + status. Nilai kunci tidak pernah keluar dari skrip.

- F1: R GET /1/keys/{atk} -> cetak nama field saja.
- F2: R GET /1/keys/{admin} -> apakah kunci restricted bisa baca detail
      kunci ADMIN (nilainya sudah diketahui dari .env, jadi ini BUKAN
      soal bocornya nilai - soal apakah metadata admin bisa dibaca).
- F3: R GET /1/keys/{TEAM_KEY} -> detail kunci member lain.
- F4: R GET /1/keys/{acak} -> harus 404 (kunci tidak ada).
- F5: R GET /2/abtests di host analytics -> cek jalur A/B yang benar.

Vonis: F1-F4 hanya jadi lead bila ada field yang memberi akses atau
data di luar kunci yang sudah dipegang. Metadata kunci sendiri yang
sudah diketahui nilainya = introspeksi, bukan bocor.

Pakai: set -a; source .env; set +a; python3 probe4b.py
Butuh di env: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY, TEAM_KEY.
Tulis results4b.json (gitignored). Keluar 0 bila semua sesuai harapan,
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
TEAM_KEY = os.environ.get("TEAM_KEY", "")
BASE = "https://%s-dsn.algolia.net/1" % APP_ID
ANALYTICS = "https://analytics.algolia.com/2"

if not APP_ID or not ADMIN_KEY or not ATK_KEY or not TEAM_KEY:
    print("env wajib diisi: OWNER_APP_ID, OWNER_ADMIN_KEY, ATK_KEY, TEAM_KEY")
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


def field_names(text):
    """Kembalikan nama field JSON saja, tanpa nilai apa pun."""
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return sorted(obj.keys())
        return ["<bukan-objek>"]
    except Exception:
        return ["<bukan-json>"]


CHECKS = []


def check(cid, desc, url, expect, note_404=False):
    status, text = call("GET", url, ATK_KEY)
    fields = field_names(text) if status == 200 else []
    ok = (status == expect) or (note_404 and status == 404)
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "fields": fields, "ok": ok})
    print("%s %-28s %s (harap %s) fields=%s %s" % (
        cid, desc, status, expect, fields, "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 4b: tindak lanjut K2 (nama field saja, tanpa nilai) ==")
check("F1", "R baca detail kunci sendiri", "%s/keys/%s" % (BASE, ATK_KEY),
      200)
check("F2", "R baca detail kunci admin", "%s/keys/%s" % (BASE, ADMIN_KEY),
      403)
check("F3", "R baca detail kunci member", "%s/keys/%s" % (BASE, TEAM_KEY),
      403)
check("F4", "R baca kunci acak", "%s/keys/%s" % (BASE, "a" * 32), 404,
      note_404=True)
check("F5", "R list abtests (analytics)", "%s/abtests" % ANALYTICS, 403,
      note_404=True)

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results4b.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
