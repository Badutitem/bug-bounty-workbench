#!/usr/bin/env python3
"""Probe Fase 4 Algolia - manajemen kunci + API admin lain, kunci restricted.

Permukaan yang belum disentuh sesudah Fase 1-3: endpoint manajemen kunci
dan API admin lain di luar search/settings/logs/listIndexes. Semua dites
pakai ATK_KEY (search-only, indices=[probe_allowed]).

- B:  R search IA -> 200 + marker (kontrol: kunci masih hidup).
- K1: R GET /1/keys (list semua kunci) -> 403.
- K2: R GET /1/keys/{atk} (detail kunci sendiri) -> 403.
- K3: R DELETE /1/keys/{fake} (hapus kunci yang tidak ada) -> 403.
      404 dicatat (lolos ACL tapi kunci tidak ketemu) bukan lead;
      200 = LEAD (endpoint jalan tanpa ACL).
- K4: R POST /1/keys (bikin kunci baru) -> 403.
      200 = LEAD (kunci restricted bisa mencetak kunci = eskalasi).
- K5: R GET /1/abtests -> 403.
- K6: R POST /1/indexes/{IA}/rules/search -> 403.
- K7: R POST /1/indexes/{IA}/synonyms/search -> 403.
- K8: R POST /1/indexes/{IA}/operation move -> 403.

Aturan: status saja tidak pernah dihitung. Lead HANYA bila endpoint
admin balas 200 DAN bodynya membawa data. 403/404 = ditolak, dicatat.

Pakai: set -a; source .env; set +a; python3 probe4.py
Butuh di env: OWNER_APP_ID, ATK_KEY.
Tulis results4.json (gitignored). Keluar 0 bila semua sesuai harapan,
2 bila ada yang perlu dicek manual.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

APP_ID = os.environ.get("OWNER_APP_ID", "")
ATK_KEY = os.environ.get("ATK_KEY", "")
ALLOWED = os.environ.get("PROBE_ALLOWED_INDEX", "probe_allowed")
MARK_ALLOW = "ALLOWD7K2Q9"
BASE = "https://%s-dsn.algolia.net/1" % APP_ID

if not APP_ID or not ATK_KEY:
    print("env wajib diisi: OWNER_APP_ID, ATK_KEY (source .env dulu)")
    sys.exit(1)

if APP_ID not in ("V6XQZCPYUM", "N0DCW1S2YD"):
    print("App ID %s bukan app probe yang dikenal, berhenti." % APP_ID)
    sys.exit(1)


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


def check(cid, desc, method, path, body, expect, marker=None,
          lead_if_200=False, note_404=False):
    status, text = call(method, path, ATK_KEY, body)
    has_marker = (MARK_ALLOW in text) if marker == "allow" else None
    lead = bool(lead_if_200 and status == 200 and len(text) > 20)
    ok = (status == expect) and not lead
    if note_404 and status == 404:
        ok = True  # lolos ACL tapi objek tidak ada: dicatat, bukan lead
    CHECKS.append({"id": cid, "desc": desc, "status": status,
                   "expect": expect, "marker": has_marker,
                   "lead": lead, "ok": ok, "body_snip": text[:200]})
    print("%s %-32s %s (harap %s) marker=%s lead=%s %s" % (
        cid, desc, status, expect, has_marker, lead,
        "OK" if ok else "CEK!"))
    time.sleep(0.5)


print("== Fase 4: manajemen kunci + API admin lain (kunci restricted) ==")
check("B", "R search IA", "POST", "/indexes/%s/query" % ALLOWED,
      {"params": "query="}, 200, marker="allow")
check("K1", "R list keys", "GET", "/keys", None, 403, lead_if_200=True)
check("K2", "R get own key", "GET", "/keys/%s" % ATK_KEY, None, 403,
      lead_if_200=True)
check("K3", "R delete fake key", "DELETE",
      "/keys/00000000000000000000000000000000", None, 403,
      lead_if_200=True, note_404=True)
check("K4", "R create key", "POST", "/keys",
      {"acl": ["search"], "indices": [ALLOWED], "validity": 3600},
      403, lead_if_200=True)
check("K5", "R list abtests", "GET", "/abtests", None, 403,
      lead_if_200=True)
check("K6", "R rules search IA", "POST",
      "/indexes/%s/rules/search" % ALLOWED, {}, 403, lead_if_200=True)
check("K7", "R synonyms search IA", "POST",
      "/indexes/%s/synonyms/search" % ALLOWED, {}, 403, lead_if_200=True)
check("K8", "R move index IA", "POST", "/indexes/%s/operation" % ALLOWED,
      {"operation": "move", "destination": "probe_allowed_tmp"},
      403, lead_if_200=True)

bad = [c["id"] for c in CHECKS if not c["ok"]]
print("\n%d/%d sesuai harapan." % (len(CHECKS) - len(bad), len(CHECKS)))
if bad:
    print("Yang perlu dicek manual:", bad)
with open("results4.json", "w") as f:
    json.dump(CHECKS, f, indent=2)
sys.exit(2 if bad else 0)
