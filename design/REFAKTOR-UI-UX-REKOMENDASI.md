# Rekomendasi Refaktor Desain & Alur Aplikasi — MARK LVI (JARVIS)

> Dokumen ini adalah **daftar rekomendasi refaktor UI/UX** yang akan diimplementasikan
> oleh Python Developer. Setiap item menyebut **apa**, **di mana** (file), **mengapa**,
> dan **bentuk implementasinya**. Prioritas diurut dari dampak terbesar dulu.

> Sumber analisis: `design/NEW-UI-DESIGN.md`, `docs/design/00-principles.md`,
> `docs/design/01-tokens.md`, `docs/design/02-screens.md`, `design/new-ui-proposal-ANALISIS.md`,
> `design/REVISI-1-STATUS.md`, serta pembacaan langsung `ui/`. Tanggal: 2026-11-28.

---

## Prioritas ringkasan

| Kelompok | Item | Prioritas |
|---|---|---|
| A. Arsitektur alur & navigasi | R1–R5 | Tinggi |
| B. Sistem desain & token | R6–R10 | Tinggi |
| C. Refaktor per permukaan | R11–R16 | Menengah–Tinggi |
| D. Kejujuran keadaan (gap) | R17–R19 | Menengah |
| E. Aksesibilitas & input | R20–R22 | Menengah–Rendah |
| F. Verifikasi & pengujian | R23–R25 | Tinggi |

---

## A. Arsitektur alur & navigasi

### R1 — Satu sumber halaman, bukan dua permukaan yang sama
**Masalah:** Ada dua permukaan yang menghitung hal yang sama: **panel baki**
(`ui/pages_memory.py`, `ui/pages_routines.py`, `ui/pages_tools.py`, `ui/pages_admin.py`,
`ui/pages_security`…) dan **ruang kerja desktop** (`ui/desktop_memory.py`,
`ui/desktop_routines.py`, `ui/desktop_tools.py`, `ui/desktop_settings.py`,
`ui/desktop_security.py`…). Memori, rutinitas, alat, keamanan ada di keduanya dengan
pembuatan dan interaksi yang berbeda. Ini adalah beban perawatan terbesar dan sumber
ketidakkonsistenan alur.

**Mengapa:** Pengguna membuka memori dari dua jalan dan mendapat perilaku/penampilan
berbeda. Setiap perubahan harus dibuat dua kali.

**Implementasi:**
- Buat **satu set builder/model bagian** (`ui/panels/` atau `core/panel_model/`) yang
  dipakai oleh kedua permukaan. Model data dan builder widget bersifat **Qt-widget
  independen dari lokasi render**.
- Panel baki memakai builder ringkas (460 px), desktop memakai builder lebar
  (sidebar + konten). Mereka memakai **model yang sama**, hanya *layout* berbeda.
- Hapus duplikasi data-access; satu fungsi `load_memory()`, satu `save_memory()`.
- **Acuan visual:** `design/new-ui-proposal/unified-surfaces-flow.png`.

### R2 — Satu jalur navigasi kanonik untuk "detail"
**Masalah:** Dari panel baki, buka kartu memori → halaman `memory_one` **di dalam
panel**. Dari desktop, buka memori → `MemoryCard` dalam **jendela ruang kerja**.
Alur "detail" punya dua jalur berbeda.

**Mengapa:** Pengguna tidak bisa menebak ke mana ia akan pergi. Ini melanggar prinsip
"satu panel, satu kolom, satu tugas" (prinsip 1).

**Implementasi:**
- Definisikan **satu router kanonik** untuk detail: halaman detail selalu **dalam
  permukaan yang sedang dibuka** (panel jika di panel, workspace jika di desktop).
- `PanelNavigationMixin.set_page` dan router desktop harus memanggil **rute detail
  yang sama**, hanya di-mount ke wadah yang berbeda.
- Tambahkan tes: dari setiap permukaan, membuka detail memori selalu berakhir pada
  model yang sama.
- **Acuan visual:** `design/new-ui-proposal/detail-navigation-flow.png`.

### R3 — Pisahkan "navigasi utama" dari "daftar lebih banyak"
**Masalah:** Panel memiliki segmen navigasi (Orb / Riwayat / Memori / Alat /
Pengaturan) **dan** daftar halaman `more` yang membuka halaman-halaman yang tidak ada
di segmen. 13 halaman dikabarkan sebagai "13 layar", tetapi segmen hanya 5.

**Mengapa:** Pengguna tidak tahu di mana menemukan halaman (contoh: Brand, Penyiap,
Gestur) — mereka tersembunyi di `more`. Flow discoverability buruk.

**Implementasi:**
- Jadikan **segmen = kelompok** (seperti `02-screens.md` "Ringkasan: 13 halaman,
  3 kelompok"), bukan halaman per halaman.
- Setiap segmen membuka daftar halaman dalam kelompoknya (gulir). Ini mengubah
  `more` dari daftar rawak menjadi struktur berkelompok yang bisa dipahami.
- `page_registry.py` sudah punya urutan; tambahkan kolom **kelompok** ke registry.
- **Acuan visual:** `design/new-ui-proposal/grouped-navigation-panel.png`.

### R4 — Alur padaboarding yang koheren dengan kemajuan
**Masalah:** `core/onboarding.py` sudah punya 4 langkah, tetapi layar
`ui/setup_screen.py` + `ui/setup_window.py` (izin mikrofon) terasa seperti pintu
tunggal. Board 7 + 22 (pilihan presensi + izin mic) belum terasa sebagai satu alur.

**Mengapa:** Onboarding adalah momen pertama; alur yang terputus merusak kesan
"ambient dan terpercaya".

**Implementasi:**
- Susun **satu alur onboarding bertahap** dengan **indikator kemajuan** (langkah 1/4):
  1. Pilih cara hadir (presensi: desktop penuh / baki / headless) — board 22.
  2. Izin mikrofon — board 7.
  3. Verifikasi suara (opsional, lihat R18) — board 14.
  4. Konfirmasi ringkasan privasi + masuk ke desktop.
- Setiap langkah punya tombol **Kembali** dan **Lanjut**; tombol X ditolak sampai
  di simpan (sudah diterapkan di `setup_window.py`) — dipertahankan.
- Progress bar memakai token, bukan angka mati.
- **Acuan visual:** `design/new-ui-proposal/onboarding-flow.png`.

### R5 — Kembali dan riwayat panel yang konsisten
**Masalah:** `PanelNavigationMixin` punya `_page_history`, tetapi desktop workspace
memiliki navigasi sidebar yang tidak punya konsep "kembali" yang seragam.

**Mengapa:** Dua model navigasi berbeda membingungkan saat pengguna berpindah permukaan.

**Implementasi:**
- Buat **satu kelas navigasi riwayat** (`core/panel_nav.py`, murni, tanpa Qt) yang
  dipakai panel dan workspace: push/pop/replace/reset.
- Tombol **Kembali** ada di kedua permukaan dan mengikuti riwayat yang sama.
- Tes: setiap permukaan merespons Kembali dengan perilaku yang sama.
- **Acuan visual:** `design/new-ui-proposal/navigation-history-flow.png`.

---

## B. Sistem desain & token

### R6 — Paksa aturan "tidak ada angka piksel di halaman"
**Masalah:** `docs/design/01-tokens.md` menetapkan "halaman tidak boleh memuat angka
piksel", tetapi banyak `ui/pages_*.py` masih memakai angka mati dan 102 `setGeometry`
manual (catatan `00-principles.md`). Aturan ini tidak ditegakkan.

**Mengapa:** Setiap angka mati adalah drift. Satu angka salah = tumpang tindih.

**Implementasi:**
- Pindah semua ukuran ke **token** (`ui/tokens.py`): `BODY`, `CARD_TITLE`, `S1`–`S8`,
  `R_CARD`, `R_PILL`, pitch 76, dll.
- Buat **tes grep** (`tests/test_token_usage.py`): cari angka piksel di
  `ui/pages_*.py` dan `ui/desktop_*.py`; gagal jika ada angka yang bukan token.
- Konversi per file, prioritas halaman yang paling sering berubah (memory, tools,
  security).
- **Acuan visual:** `design/new-ui-proposal/token-enforcement-flow.png`.

### R7 — Jadikan token warna **satu penulis**
**Masalah:** Warna hidup di `ui/theme.py` (class `C`), `ui/tray_theme.py` (`PALETTES`),
dan `ui/tokens.py`. Tiga sumber untuk satu hal.

**Mengapa:** Perubahan palette harus dilakukan di tiga tempat; bisa bertabrakan.

**Implementasi:**
- Buat **satu sumber palette** (`ui/palette.py`) yang me-re-export nilai ke
  `theme.C` dan `tray_theme.PALETTES`. `theme.py` dan `tray_theme.py` hanya membaca.
- Tambahkan **palet `high-contrast`** (R21) ke sumber ini.
- Tes: setiap warna di `theme.C` dan `PALETTES` bernilai sama dengan `palette.py`.
- **Acuan visual:** `design/new-ui-proposal/palette-source-flow.png`.

### R8 — Satu set komponen bersama yang dibaca, bukan digambar ulang
**Masalah:** Saklar, pil, segmen, kartu digambar ulang di banyak halaman.

**Mengapa:** `01-tokens.md` mengatakan komponen "dibaca, bukan digambar ulang".

**Implementasi:**
- Letakkan builder `switch`, `pill`, `segment`, `card`, `scroll_list` di
  `ui/components.py` (sudah ada sebagian) dan **gunakan di semua halaman**.
- Halaman `ui/pages_*.py` dan `ui/desktop_*.py` harus memakai builder ini.
- Hapus implementasi lokal yang duplikat.
- **Acuan visual:** `design/new-ui-proposal/shared-components-sheet.png`.

### R9 — Sinkronkan skema dua tema (gelap/terang) sebagai properti, bukan halaman
**Masalah:** `02-screens.md` sudah merekomendasikan tema terang menjadi **properti
panel**, bukan halaman. Registry masih punya halaman `light` (board 18).

**Mengapa:** "Menampilkan hal yang sama tapi terang" bukan tugas halaman (prinsip 1).

**Implementasi:**
- Jadikan tema **sakelar properti** di kepala panel (gelap / terang / kontras tinggi),
  bukan halaman di `more`.
- Hapus halaman `light` dari registry, atau jadikan hanya **pratinjau** yang dibuka
  dari halaman Brand.
- Header segmen tema berlaku ke seluruh panel langsung.
- **Acuan visual:** `design/new-ui-proposal/theme-switcher-panel.png`.

### R10 — Penomor dan hierarki teks yang konsisten
**Masalah:** Token sudah mendefinisikan 6 peran / 5 ukuran. Tetapi implementasi masih
mencampur 10, 10.5, 11, 11.5, 12 px (catatan lama `00-principles.md`).

**Mengapa:** Hierarki yang tidak terlihat bukan hierarki.

**Implementasi:**
- Pakai token teks secara ketat; hapus ukuran intermediate.
- Tambahkan tes yang memvalidasi **hanya** ukuran token yang muncul di stylesheet
  dan paint.
- **Acuan visual:** `design/new-ui-proposal/type-scale-sheet.png`.

---

## C. Refaktor per permukaan

### R11 — Ruang kerja desktop: satu sidebar, isi gulir, kepala tetap
**Masalah:** Desktop workspace (`ui/desktop_navigation.py`) punya sidebar + konten,
tetapi beberapa halaman masih menulis angka mati dan tidak semua isi bisa digulir.

**Mengapa:** Prinsip 2 ("semua yang tumbuh bisa digulir") berlaku di kedua permukaan.

**Implementasi:**
- Setiap halaman desktop memakai kerangka **kepala tetap → isi gulir → aksi tetap**
  (sama seperti panel).
- Gunakan `QScrollArea` yang sudah dipasang di `_build()`; pastikan widget dalam
  scroll bersifat *resizable* dan isi tidak mati pada tinggi tertentu.
- Token spacing (S5 tepi 24 px desktop, S7, S8) dipakai konsisten.
- **Acuan visual:** `design/new-ui-proposal/desktop-page-framework.png`.

### R12 — Dashboard "Ruang kerja" sebagai pusat yang hidup
**Masalah:** `_dashboard()` di `desktop_navigation.py` adalah kumpulan kartu statis +
3 metric. Tidak ada ringkasan sesi, tidak ada akses ke perintah suara/gestur.

**Mengapa:** Dashboard adalah halaman pertama desktop; ia harus menjawab "apa yang
sedang terjadi" dalam satu pandangan.

**Implementasi:**
- Tambahkan **ringkasan sesi** (teks) dari `core/session_summary.py` di kartu utama.
- Tambahkan **status perangkat** (CPU/RAM, dari `MetricsSampler`) dan **status
  provider/quota** jika tersedia.
- Buat kartu akses ke **mode suara** dan **kontrol gestur** langsung dari dashboard.
- **Acuan visual:** `design/new-ui-proposal/dashboard-workspace.png`.

### R13 — Halaman Memori: unifikasi dan tindakan
**Masalah:** Memori ada di dua permukaan (R1). Juga "sumber/keyakinan" tidak tersedia
(store tidak punya), penghapusan massal belum ada.

**Mengapa:** Board 9/10 menggambar detail memori dengan sumber; implementasi menulis
"tidak disimpan" — itu jujur, tetapi perlu konsisten di kedua permukaan.

**Implementasi:**
- Satu halaman memori kanonik (R1) dengan: daftar gulir, hitung dari store, kartu
  (kunci + nilai + hapus), aksi bawah (Tambah memori, Hapus semua).
- Detail memori: jika tidak punya sumber, **baris sumber tidak digambar** (bukan
  diisi "—"), sesuai `02-screens.md`.
- Tambahkan **Hapus semua** dengan konfirmasi dua tahap (default Batal).
- **Acuan visual:** `design/new-ui-proposal/memory-panel.png`.

### R14 — Halaman Rutinitas: buat, nonaktifkan, dan jujur soal jadwal
**Masalah:** Rutinitas ada di panel dan desktop; builder hanya satu baris (HH:MM +
perintah); jadwal selain harian tidak ada; scheduler menandai saat diambil bukan saat
berhasil.

**Mengapa:** Board 11 menggambar rutinitas terjadwal; perlu konsisten dan jujur
tentang batasan.

**Implementasi:**
- Satu halaman rutinitas kanonik: daftar gulir (aktif/nonaktif), saklar per item,
  tombol **Buat rutinitas**.
- Builder: parse jadwal sederhana + perintah, **pratinjau tersusun** sebelum simpan.
- Tulis **kejujuran batasan** di halaman: jadwal selain harian belum tersedia;
  pengiriman yang gagal tidak diulang.
- **Acuan visual:** `design/new-ui-proposal/routines-panel.png`.

### R15 — Halaman Alat: satu model untuk panel dan desktop
**Masalah:** Alat ada di `pages_tools.py` dan `desktop_tools.py`; clipboard, cari
berkas, dan "susun jendela" memiliki perilaku berbeda.

**Mengapa:** "Susun jendela" UI ada tetapi perilaku OS belum (record of gaps).

**Implementasi:**
- Satu daftar alat kanonik dari registry.
- **Susun jendela**: hapus dari UI **atau** tulis kalimat "belum ada di build ini"
  (desain jujur). Jangan menggambar kontrol yang tidak bekerja.
- Clipboard: tampilkan teks terkini, bedakan kegagalan baca, tombol dinonaktifkan
  jika kosong (sudah ada di analisis — dipertahankan).
- Pencarian berkas: nyatakan batasannya (hanya nama berkas di Documents/Downloads/
  Desktop, bukan bahasa alami) di keterangan.
- **Acuan visual:** `design/new-ui-proposal/tools-panel.png`.

### R16 — Halaman Keamanan: unifikasi tingkat risiko + verifikasi suara
**Masalah:** Keamanan ada di panel (`pages_admin`/`desktop_security`) dan menggelar
tiga tingkat risiko, switch vision, konfirmasi. Mode tamu dihapus. Verifikasi suara
(`core/voice_auth.py`) belum punya permukaan.

**Mengapa:** Board 14 menggambar verifikasi suara; ini prioritas keamanan tertinggi.

**Implementasi:**
- Satu halaman keamanan kanonik dengan: tiga kartu tingkat risiko + jumlah aksi,
  switch vision layar/kamera, log aktivitas, **kartu Verifikasi Suara**.
- Verifikasi suara: permukaan pendaftaran (rekam N sampel + meter level + playback
  cek), status chip "Terverifikasi", keadaan orb "verify". Sampel disimpan **lokal**.
- **Acuan visual:** `design/new-ui-proposal/voice-verification.png` dan
  `design/new-ui-proposal/security-panel.png`.
- Tulis batasan: switch vision hanya mencakup jalur yang dinyatakan, bukan sandbox
  global.

---

## D. Kejujuran keadaan (gap handling)

### R17 — Satu komponen "slot kosong/absent" yang seragam
**Masalah:** Prinsip 3 ("kejujuran mengalahkan kelengkapan") diterapkan tidak
konsisten: beberapa halaman menulis "tidak tersedia", yang lain menggambar kontrol
mati tanpa penjelasan.

**Mengapa:** Slot kosong yang tidak dijelaskan terasa seperti bug; slot yang
dihapus menyembunyikan kekurangan.

**Implementasi:**
- Buat **satu builder `absent_slot(text)`** di `ui/components.py` yang menggambar
  kartu berisi satu kalimat honest.
- Semua kontrol yang belum memiliki backend memakai `absent_slot`, bukan kontrol
  mati yang menggoda.
- Daftar gap (`design/new-ui-proposal-ANALISIS.md` §4) menjadi **sumber**: setiap
  baris harus muncul sebagai `absent_slot` di permukaan yang relevan.
- **Acuan visual:** `design/new-ui-proposal/absent-slots-panel.png`.

### R18 — Health / Status panel (observabilitas)
**Masalah:** `tools_diag.py` ada, tetapi pengguna tidak melihat kondisi aplikasi
(provider, kuota, latensi, perangkat audio).

**Mengapa:** Asisten yang "jujur" harus melaporkan kondisinya sendiri (NEW-UI-DESIGN
5.2).

**Implementasi:**
- Halaman **Kesehatan** baru: kartu status provider (aktif, kuota, latensi rata-rata),
  kartu perangkat (mikrofon, speaker, kamera), indikator CPU/RAM.
- Tombol **Diagnostics** menjalankan `tools_diag` dan menampilkan hasil ringkas.
- **Acuan visual:** `design/new-ui-proposal/health-panel.png`.
- Masuk ke registry sebagai halaman (kelompok "Untuk Anda atur" atau baru).

### R19 — Ringkasan sesi & timeline tercari
**Masalah:** Riwayat ada, tetapi "tadi kita bicara apa" belum terstruktur.

**Mengapa:** Melengkapi prinsip jujur dan memori.

**Implementasi:**
- Halaman Riwayat diperluas: **pencarian teks**, **filter waktu**, dan kartu
  **Ringkasan hari ini** dari `core/session_summary.py`.
- Klik ringkasan → lompati ke transkrip asli.
- Tulis bahwa ringkasan adalah **ringkasan model**, bukan transkrip.
- **Acuan visual:** `design/new-ui-proposal/history-session-summary.png`.

---

## E. Aksesibilitas & input

### R20 — Navigasi keyboard penuh
**Masalah:** Kontras tinggi sudah ada, tetapi navigasi keyboard belum.

**Mengapa:** Papan ketik adalah aksesibilitas dasar.

**Implementasi:**
- Set **tab-order** dan **label aksesibilitas** (`setAccessibleName`) di semua
  permukaan (segmen, saklar, kartu, tombol kembali, tombol aksi).
- Tombol **Enter** untuk utama, **Esc** untuk tutup (sudah ada di beberapa —
  diperluas ke semua).
- Tes: setiap kontrol bisa dijangkau dan di-trigger lewat keyboard.
- **Acuan visual:** `design/new-ui-proposal/keyboard-navigation-panel.png`.

### R21 — Palet kontras tinggi sebagai properti panel
**Masalah:** `PALETTES` punya dark/light; kontras tinggi sudah diimplementasi
(`palette high`) tetapi belum sebagai sakelar yang konsisten di kedua permukaan.

**Mengapa:** Pengguna dengan gangguan penglihatan membutuhkan opsi kontras lebih tinggi.

**Implementasi:**
- Sakelar tema **tiga keadaan**: gelap / terang / kontras tinggi, berlaku ke seluruh
  panel dan workspace dari satu sumber palette (R7).
- Validasi kontras WCAG AA (sudah lolos) untuk ketiganya; tambahkan tes.
- **Acuan visual:** `design/new-ui-proposal/high-contrast-panel.png`.

### R22 — Kurangi gerak (reduce motion) yang benar-benar diterapkan
**Problema:** Toggle "kurangi gerak" ada, tetapi di beberapa permukaan gerak dekoratif
masih muncul.

**Mengapa:** Toggle yang tidak diterapkan adalah klaim palsu.

**Implementasi:**
- Pasang `reduced_motion` ke **semua** animasi: orb, voice overlay, toast,
  command bar.
- Tes: dengan reduce motion aktif, tidak ada animasi berjalan.
- **Acuan visual:** `design/new-ui-proposal/reduce-motion-diagram.png`.

---

## F. Verifikasi & pengujian

### R23 — Satu tes "halaman vs board" otomatis
**Masalah:** Board 18 (token terang) hanya diverifikasi via render offscreen; board
12 dan lainnya perlu verifikasi visual manual.

**Mengapa:** Drift antara gambar dan implementasi tidak terdeteksi otomatis.

**Implementasi:**
- Perluas `tests/test_board_pages.py` gaya: setiap board di registry harus punya
  tes yang memeriksa elemen kunci (judul, subjudul dari store, aksi).
- Tambahkan **render offscreen** untuk tema gelap/terang/kontras pada setiap halaman
  dan bandingkan elemen (bukan pixel-exact).

### R24 — Tes kebijakan murni + tes permukaan
**Masalah:** Konvensi repo sudah meminta tes kebijakan murni (tanpa Qt) + tes
permukaan dengan stub. Tidak semua halaman punya ini.

**Mengapa:** Keandalan refaktor bergantung pada cakupan tes.

**Implementasi:**
- Untuk setiap refaktor di A–E, tambahkan **tes kebijakan murni** di `core/` (tanpa
  Qt) dan **tes permukaan** di `tests/` dengan stub.
- Tes harus menyebutkan **apa yang tidak bisa dilakukan** (gaya
  `docs/verification.md`).

### R25 — Catatan gap yang diperbarui
**Masalah:** `design/new-ui-proposal-ANALISIS.md` §4 mencatat gap; setelah refaktor,
beberapa gap akan tertutup.

**Mengapa:** Catatan gap harus tetap akurat agar tidak ada klaim palsu.

**Implementasi:**
- Perbarui daftar gap setiap kali sebuah gap ditutup (R15, R17, R18).
- Setiap slot yang masih kosong tetap tercatat dan muncul sebagai `absent_slot`.

---

## Acuan visual tambahan (halaman sistem desain)

Mockup tambahan untuk halaman dan keadaan dari sistem desain (`docs/design/02-screens.md`
dan keadaan khusus `NEW-UI-DESIGN.md`) yang akan direfaktor, sebagai acuan visual
pendukung:

| Mockup | Halaman / Keadaan | Kegunaan |
|---|---|---|
| `memory-detail-panel.png` | Detail memori (board 10) | Satu fakta dengan konteks; sumber yang tidak ada ditulis jujur |
| `plugins-panel.png` | Plugin (board 16) | Daftar plugin + toggle; sinkron ponsel/kode pasangan sebagai slot absent |
| `help-panel.png` | Bantuan (board 13) | Daftar topik bantuan + pratinjau jawaban yang tidak tersedia |
| `gestures-panel.png` | Gestur (board 19) | Daftar gestur + arti + status "ubah belum ada" |
| `brand-orb-status-sheet.png` | Brand & status orb (board 20/21) | Lembar spesifikasi: swatch palet + empat status orb via siluet |
| `risk-confirmation-banner.png` | Konfirmasi risiko (14a) | Banner persetujuan dua tahap, default Batal, ikon amber |
| `focus-idle-states.png` | Fokus & Senyap (05a/05b) | Dua keadaan ambient: toast ditahan saat fokus, orb memudar saat senyap |
| `mic-consent-screen.png` | Izin mikrofon (board 7/12) | Layar izin mik sekali, kalimat privasi, saklar + Izinkan/Nanti |
| `accessibility-full-panel.png` | Aksesibilitas penuh (board 15) | Bahasa, ukuran teks, kontras, gerak, gestur — satu halaman |
| `history-undo-panel.png` | Riwayat + Urungkan (08a) | Daftar urungkan sesi + aksi undo pada item terbaru |
| `toast-states.png` | Toast (keadaan notifikasi) | Tiga keadaan toast: normal, ditahan saat fokus, error |
| `light-theme-permissions.png` | Izin tema terang (board 18) | Halaman izin dalam palet terang — verifikasi visual board 18 |
| `avatar-expressions-sheet.png` | Wajah/avatar (komponen) | Lima ekspresi asisten: idle, listening, speaking, thinking, error |
| `routine-builder-panel.png` | Builder rutinitas (R14) | Input bahasa alami → pratinjau jadwal tersusun → simpan |
| `voice-verification-registration.png` | Verifikasi suara — pendaftaran (R16) | Keadaan rekam: orb + meter level + sampel ke-n dari N |
| `form-fill-review-panel.png` | Isi form tinjau dulu (board 13) | URL + nilai + pratinjau plan → "Tinjau & terapkan" |
| `window-tiling-panel.png` | Susun jendela (board 12 gap) | UI tiga thumbnail + kalimat jujur: preferensi tersimpan, belum memindahkan jendela OS |
| `plugin-permission-dialog.png` | Tinjau izin plugin (R16/R17) | Dialog izin per plugin sebelum aktivasi; bukan sandbox |
| `phone-pairing-panel.png` | Kode pasangan ponsel (board 16) | Kode satu-kali-pakai + tombol buat kode/pasang/putus |
| `health-diagnostics-panel.png` | Health — diagnostics berjalan (R18) | Keadaan menjalankan diagnostics: status + hasil per cek |
| `chat-main-surface.png` | Percakapan utama (board 1) | Orb + bubble obrolan + empat kartu aksi cepat + kolom perintah |
| `command-bar-suggestion-menu.png` | Command bar — menu saran (board 2) | Dropdown saran yang hanya mengisi draf, tidak mengirim |
| `dictation-read-screen-panel.png` | Dikte & baca layar (board 13) | Kartu dikte aktif + kartu baca layar jujur (belum tersedia) |
| `memory-empty-state-panel.png` | Memori — keadaan kosong | Slot kosong jujur + "Tambah memori" |
| `command-bar-states.png` | Command bar — keadaan kosong & gagal (board 2) | Dua keadaan: tanpa hasil + kirim gagal dengan tombol coba lagi |
| `routine-detail-panel.png` | Detail rutinitas (R14) | Satu rutinitas: jadwal, saklar jeda, perintah, status, ubah/hapus |
| `screenshot-capture-panel.png` | Tangkapan layar (board 12) | Pratinjau tangkapan + aksi simpan/anotasi/salin |
| `light-theme-routines-panel.png` | Rutinitas tema terang (board 17) | Varian tema terang dari halaman rutinitas |
| `voice-mode-overlay.png` | **Refaktor** — Mode suara (board 4) | Overlay penuh: glow tepi, orb kaca, pil transkrip, bar level, footer jujur |
| `gesture-control-panel.png` | **Refaktor** — Kontrol gestur (board 3) | Tile kamera + kerangka 21 sendi + pil gestur + kalimat jujur opt-in |
| `screen-reader-panel.png` | Baca layar (board 13, fitur baru) | Pratinjau region + hasil teks + status vision + kalimat jujur |
| `tray-panel-main.png` | **Refaktor** — Panel baki utama (board 5) | Segmentasi berkelompok + kartu aksi 2 kolom + percakapan + perintah |
| `desktop-modules-panel.png` | Ruang kerja — Modul (desktop) | Sidebar + status perangkat + kisi modul inti |
| `desktop-settings-panel.png` | Ruang kerja — Pengaturan (desktop) | Sidebar + daftar pengaturan + segmen tema |
| `desktop-welcome-panel.png` | Ruang kerja — Panduan awal (desktop) | Orb besar + langkah-langkah mulai + tombol buka |
| `face-bubble-overlay.png` | **Refaktor** — Wajah melayang (face bubble, opt-in) | Bubble wajah melayang di desktop dengan glow, mode opt-in |
| `phone-pairing-flow.png` | Pairing device phone (R16/board 16) | Alur lengkap: kode satu-kali-pakai + perangkat terpasang + lanjut di ponsel |
| `remote-jarvis-dashboard.png` | Remote Jarvis (dashboard jarak jauh) | Dashboard ponsel: orb, status sesi, aksi cepat, kolom perintah jarak jauh |
| `tray-panel-full.png` | Panel baki utama (board 5, lengkap) | Panel 460×660 utuh: segmen kelompok + kartu aksi + percakapan + indikator + perintah |

## Urutan implementasi yang disarankan (bagi Python Developer)

1. **R6 + R7 + R8 + R10** — sistem desain & token dulu (fondasi untuk semua halaman).
2. **R1 + R2 + R3 + R5** — arsitektur alur & navigasi (mengurangi duplikasi terbesar).
3. **R11 + R13 + R14 + R15 + R16** — per permukaan (satu per satu, pakai token).
4. **R9 + R17 + R18 + R19** — kejujuran keadaan dan halaman baru (Health, ringkasan).
5. **R4** — alur onboarding.
6. **R20 + R21 + R22** — aksesibilitas.
7. **R23 + R24 + R25** — verifikasi & pengujian (berjalan bersama setiap fase).

## Catatan prinsip yang tidak boleh dilanggar

- **Kejujuran mengalahkan kelengkapan** (prinsip 3): slot yang tidak bisa diisi tetap
  digambar dengan kalimat honest, tidak dihapus dan tidak dikarang.
- **Satu panel, satu kolom, satu tugas** (prinsip 1): tidak ada halaman dengan dua
  tujuan; tema terang adalah properti, bukan halaman.
- **Semua yang tumbuh bisa digulir** (prinsip 2): daftar panjang selalu di wadah
  gulir, kepala dan aksi bawah tetap.
- **Warna menandakan status** (prinsip 5): sian = aksi/aktif, amber = risiko, abu =
  tidak ada; warna tidak pernah satu-satunya penanda.
