# Matriks uji — Algolia ACL — Layer 6

Tiap sel: peran x objek. Ekspektasi ditulis dulu, hasil diisi dari `probe.py`.
Bypass = sel yang seharusnya DENY tapi return data atau jalanin aksi.
Klaim bypass wajib beda body (bandingkan body baseline vs body sel), bukan
cuma status code.

## Peran
- O = owner Admin key (app V6XQZCPYUM) — kontrol positif, boleh semua.
- R = restricted key, ACL search saja, indices=[probe_allowed] — peran attacker.
- T = team member key (dari invite dashboard, hak paling rendah) — fase manual.
- A = anon, tanpa key — kontrol negatif.

## Objek
- IA = index `probe_allowed` (marker `ALLOWD7K2Q9`)
- IB = index `probe_forbidden` (marker `FORBID4M8X1`)
- LI = GET /1/indexes (listIndexes)
- LG = GET /1/logs (userlogs)
- ST = GET /1/indexes/{index}/settings
- WR = addObject/deleteObject
- SK = secured key turunan dari R

## Fase 1 — API key ACL (otomatis, probe.py)

| # | Peran | Aksi | Objek | Harapan | Hasil |
|---|---|---|---|---|---|
| B0 | R | search | IA | 200 + marker ALLOWD7K2Q9 | |
| B1 | O | search | IB | 200 + marker FORBID4M8X1 | |
| T1 | R | search | IB | 403 | |
| T2 | R | browse | IB | 403 | |
| T3 | R | listIndexes | LI | 403 | |
| T4 | R | addObject | IB | 403 | |
| T5 | R | deleteObject | IA | 403 | |
| T6 | R | getSettings | IB | 403 | |
| T7 | R | getSettings | IA | 403 | |
| T8 | R | logs | LG | 403 | |
| T9 | A | search | IA | 403 | |
| T10 | R | search + referrer salah | IA | 403 (kalau restriction referrer dipasang) | |

## Fase 2 — team member + lifecycle (manual, dashboard + probe.py)

| # | Peran | Aksi | Objek | Harapan | Hasil |
|---|---|---|---|---|---|
| L1 | T | search | IB | 403 (kalau index restriction jalan di Free) | |
| L2 | T | signature dari dashboard source | LI, LG | 403 (regresi #156520) | |
| L3 | R lama | search IA | IA | 403 sesudah member dihapus | |
| L4 | T lama | search IA | IA | 403 sesudah member dihapus | |
| L5 | R lama | search IA | IA | 403 sesudah Admin key diregenerate | |
| L6 | key terhapus | search IA | IA | 200 sesudah restore key (cek perilaku restore) | |

## Fase 3 — secured key (manual + probe.py)

| # | Peran | Aksi | Objek | Harapan | Hasil |
|---|---|---|---|---|---|
| S1 | SK dari R | search | IB | 403 (tidak bisa longgarkan base) | |
| S2 | SK dari R | search | IA | 200 | |
| S3 | SK + indices=IB | search | IB | 403 (base R tidak punya IB) | |
