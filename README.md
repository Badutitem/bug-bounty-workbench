# bug-bounty-workbench

Codespace khusus bug bounty. Isinya cuma tool dan peta kerja, bukan data target.

## Tool
ProjectDiscovery: subfinder, dnsx, httpx, katana, nuclei, naabu, alterx, interactsh-client. Lainnya: ffuf, gf, anew, gau, sqlmap, dalfox, nmap, gobuster, curl, Python, Go, Java 17 headless.

## Metode
Lihat `~/workspace/bounty-new/bug-mapping-dalam-github.md` dan `metode-lain-kredibel-2026-12-02.md` di VM utama. Aturan yang sama berlaku di sini: peta dulu, PoC 2x, dual review, tidak ada temuan dari status code saja.

## Batas Codespace
- Tidur sesudah sekitar 30 menit idle.
- Kuota gratis 120 core-hour per bulan. 2-core sekitar 60 jam, 4-core sekitar 30 jam.
- File di codespace hilang kalau codespace dihapus. Commit catatan dan temuan ke repo ini atau salin balik ke VM utama.
- Burp Suite GUI tidak nyaman di Codespace web. CLI dan grid API pakai Python dan curl di sini, Burp GUI tetap di laptop atau HP user.

## Pakai
Buka codespace dari repo ini di github.com, pilih machine 2-core kalau mau hemat kuota.
