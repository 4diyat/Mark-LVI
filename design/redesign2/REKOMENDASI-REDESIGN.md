# REKOMENDASI-REDESIGN — GENERASI 2: "Beranda Widget" (kaca organik ala film)

Sumber: percakapan desain user dengan Claude
(`https://claude.ai/share/e6be1ef8-fda9-401f-b4c8-d21cd717400c`, 2026-11-29).
Canvas: `https://claude.ai/artifact/5ecSCa1SQDFjaCSVp8Q9pf`.

ARTBOARD SUDAH TIBA: user mengekspor canvas sebagai PDF 12 halaman; setiap
halaman kini `design/redesign2/artboard-NN.jpg` (satu JPG per halaman, 960×600).
PEMETAAN NOMOR (terverifikasi visual, 2026-11-30):
    01 Suara + Gestur (organik)          07 Perangkat Terhubung
    02 Perilaku Tampilan Tangan (board 30)   08 Hologram 3D · Dua Tangan
    03 Pusat Kendali                     09 Beranda (Widget)
    04 Verifikasi & Izin                 10 Mode Fokus
    05 Briefing Pagi                     11 Atur Widget
    06 Dikte & Kendali Suara             12 Prototipe Widget (interaktif)
Fidelity piksel per artboard ditegakkan mulai sekarang. Artboard layar utama
HUD versi pertama tidak ada dalam PDF — sesuai keputusan lama, tidak diadopsi.
Artboard 12 (prototipe) adalah spesifikasi perilaku parser kata kunci, bukan
target visual.

STATUS: spesifikasi terkunci dari percakapan; implementasi berjalan
bertahap di PR #104, satu artboard per commit dengan fidelity terhadap JPG
  - artboard-02 (board 30, Perilaku Tampilan Tangan) — SELESAI (`bd30b52`);
  - artboard-09 (Beranda Widget) — SELESAI (`19c7419`): dashboard tiga
    kolom di desktop workspace (nav "Beranda Widget"), pintu bar perintah
    sungguhan, omit rule ditegakkan (Rumah pintar, Email penting, Hologram,
    Dikte, saran proaktif, verifikasi wajah TIDAK digambar);
  - artboard-10 + 11 (Mode Fokus + Atur Widget) — SELESAI (`e72a99f`):
    layar bersih (sidebar menyingsing), dock 4 widget riil + Sembunyikan
    semua, parser kata kunci prototipe (artboard-13) yang MENOLAK widget
    omit SECARA NAMA, editor preset/saklar/drag-out/sembunyi-otomatis;
  - artboard-04 (Verifikasi & Izin) — SELESAI (`b127a74`): halaman keamanan
    desktop di-skin ulang — kartu identitas (ring + pill Sidik suara TANPA
    wajah), Izin akses = kebijakan gerbang nyata, Log aktivitas = audit
    log sungguhan tanpa sumber buatan; chrome gen-1 (ekspor/tamu/vision)
    dibuang dari halaman, gerbangnya tetap dijaga tes;
  - artboard-05 (Briefing Pagi) + artboard-07 (Perangkat Terhubung) —
    SELESAI: sapaan + hitungan agenda dari jam/rutinitas NYATA (reader
    `today_agenda` yang sama dgn kartu Beranda — tanpa reader kedua), tombol
    Putar mengirim perintah `bacakan ringkasan pagi` ke sesi lewat
    `shell.on_text_command`; kartu Perangkat = hitungan sesi token server
    dasbor + kartu amber kode pairing satu-pakai NYATA (`DashboardServer.
    new_key()`); chips cuaca/komute, kartu Email, durasi bacaan, kartu
    perangkat bernama & Getar = OMIT (tanpa backend — keluar dgn nama);
  - artboard-03 (Pusat Kendali) + artboard-06 (Dikte) — SELESAI: ring
    diagnostik = reader `diagnostics_sample` yang SAMA dgn kartu Beranda
    (push metrik workspace; ring baterai hanya bila sensor terukur), kartu
    Cari = ONE load memori yang dibagi dgn panel (R1), korup → "masih
    kosong"; pad diktasi menerima transkripsi sesi lewat fan-out
    `conversation_state` (hanya kata USER), status bar = jawaban koneksi
    sesi + gelombang level audio nyata `qt_thread`; kartu Proaktif, Rumah
    pintar, Jaringan, Ringkas dokumen, pil bahasa, baris perintah suara &
    badge konfirmasi = OMIT (tanpa backend / kontrol duplikat);
  - artboard-01 (Suara + Gestur organik) + artboard-08 (Hologram 3D) —
    SELESAI: stage menggambar 21 landmark MILIK overlay (tabel tulang yang
    SAMA, aturan tampilan yang sama lewat `ui.hand_display`), legend =
    papan 21, pil "N titik sendi · Diproses lokal" diukur (fps dihitung
    dari perubahan frame landmark, bukan klaim 60); kartu Suara = ucapan
    terakhir fan-out percakapan, "Akurasi 98%" & baris Zoom/Pindahkan
    OMIT; halaman Hologram = bingkai artboard dgn stage BERSIH — penolakan
    parser sungguhan, kartu model menyatakan ketiadaan model, kartu Rumah
    pintar/kubus/lapisan TIDAK digambar;
  - gen-2 artboard SELESAI SEMUA (01–12).
  - Menu tray panel terintegrasi gen-2 (SELESAI): 9 baris RUTE baru di
    more-list — beranda(9), fokus(10), briefing(5), kendali(3), dikte(6),
    perangkat(7) di INGAT; gestur(1) di KENALI; atur(11) + keamanan(4) di
    ATUR; rute memimpin tiap grup, halaman panel menyusul. Hologram(8)
    sengaja TIDAK dirutekan (parser menolak namanya — menu tak boleh
    menjanjikan fitur yang tidak ada). Halaman panel board-14 DIHAPUS —
    "Keamanan" kini baris rute ke halaman Verifikasi & Izin desktop
    (desktop_security); data dibaca di SATU tempat. Bug nyata ketemu saat
    capture: baris anak yang dibuat di bawah parent SUDAH visible tidak
    muncul otomatis → ganti grup menggambar daftar kosong; fix `show()`
    di `build_group_list` + tes regresi visibility. Capture:
    snapshots/tray-more-{ingat,kenali,atur}.png.
  - Bug-hunt menyeluruh (SELESAI): boot+panel 17 halaman & desktop 18
    halaman × 2 ronde, lifecycle open/close 3 siklus, visibility baris
    grup, placeholder i18n 147 kunci, deeplink rejection, sweep
    [JARVIS] stdout — SEMUA BERSIH. SATU BUG DIPERBAKI: perintah widget
    ("buka briefing", "mode fokus") sebelum workspace pertama dibuka
    HILANG TANPA JAWABAN — `intercept`/`take` tetap mengklaim baris
    padahal `apply` gagal (workspace None, hanya print). Fix di
    ui/widget_command.py: klaim HANYA bila apply sukses; bar tidak
    ditutup bila workspace belum ada (garis lanjut ke sesi). +6 tes
    (tests/test_widget_command_delivery.py). providers._tests & boot
    main.py butuh modul `google`/PortAudio — keterbatasan sandbox, bukan
    bug aplikasi.
Generasi-1 (`design/redesign/`, artboard-*.png, §3–§4 REKOMENDASI-REDESIGN.md
versi lama) tetap hidup di aplikasi sampai tiap permukaan di-skin ulang.

---

## 1. Bahasa desain generasi-2 (satu kunci untuk semua permukaan baru)

- **Palet**: latar netral gelap `#171719` (BUKAN navy generasi-1);
  biru `#4b9fff`; cyan (aksen hologram); oranye `#ff6b00`; amber `#ffcc00`;
  hijau `#00ff88` (sukses/aktif).
- **Kartu kaca membulat**: radius ~28 px, blur, highlight tipis di tepi;
  TIDAK ada sudut tajam, bracket HUD, atau garis putus-putus generasi-1.
- **Kedalaman**: kartu bisa dimiringkan berperspektif 3D ringan; tiga cahaya
  lembut (biru, cyan, oranye) melayang pelan di latar; partikel kecil naik
  dari bawah.
- **Tipografi**: Space Grotesk (judul) + Inter (isi) — Orbitron HUD sudah
  DIBUANG oleh iterasi user ("masih terlihat kaku").
- **Gerak organik**: kartu bergeser dengan ease + rotasi kecil (bukan linear);
  zona tujuan berdenyut halus; gelombang suara sinus mengalir (bukan batang
  equalizer); bola orb = gradasi bernapas + dua cincin elips miring berputar.
- **Pill & chip membulat** untuk daftar gestur, jadwal, dan hasil.

## 2. Inventaris 13 artboard (urutan percakapan)

1. **Layar utama HUD (Iron Man)** — DIBUANG user, lalu hilang dari canvas;
   tidak diadopsi.
2. **Suara + Gestur Tangan (versi organik final)** — alur tiga adegan:
   (a) suara "Hei Jarvis, buka jadwal hari ini dan pindahkan ke kanan" →
   panel Suara berisi teks + gelombang + akurasi; (b) tangan kanan terlacak
   21 titik sendi, telunjuk+jempol mencubit panel Jadwal pada titik hijau
   berdenyut; (c) panel + tangan bergeser bersama ke zona "Lepaskan untuk
   menyematkan", kembali untuk mengulang. Panel gestur: legenda **Cubit +
   Tahan (aktif), Geser, Telapak Terbuka, Dua Tangan**. Orb kecil dengan
   cincin berputar. Status bar bawah: 60 FPS, 21 titik, **"Diproses lokal"**.
3. **Status Tangan + Pengaturan** — tiga kondisi tampilan tangan berdampingan:
   **tidak ada tangan** (layar bersih, hanya orb+panel) / **terdeteksi**
   (kerangka tipis transparan) / **gestur aktif** (menyala penuh, titik
   cubit berpendar, panel terhubung). Panel pengaturan: gaya visual
   (kerangka penuh / kursor titik / mati — gestur tetap bekerja), sensitivitas
   gestur, waktu hilang otomatis (~1 detik fade-out setelah tangan hilang),
   privasi (**indikator kamera selalu terlihat**, proses lokal, simpan
   rekaman). ATURAN PERILAKU yang sudah disetujui user: tangan HANYA muncul
   saat terdeteksi kamera; fade in/out; tiga tingkat tampilan.
4. **Pusat Kendali** — diagnostik melingkar CPU/memori/baterai + jaringan;
   rumah pintar (lampu, pendingin, pintu, musik); saran proaktif Jarvis
   ("membuka materi 15 menit sebelum rapat", tombol **Buka sekarang / Nanti**);
   cari & analisis (hasil dokumen + tombol Ringkas); orb tengah + transkrip.
5. **Verifikasi + Izin** — verifikasi identitas sidik suara + wajah dengan
   cincin hijau terisi; daftar izin per kategori (pembayaran dinonaktifkan,
   hapus berkas selalu tanya); log aktivitas yang mencatat SUMBER tiap aksi
   (suara atau gestur).
6. **Briefing Pagi** — sapaan + ringkasan hari ini; tombol putar ringkasan
   dengan gelombang suara; tiga prioritas; agenda timeline; email penting.
7. **Dikte & Kendali Suara** — draf email sedang didikte, kursor berkedip,
   indikator rekam + gelombang, pilihan bahasa Indonesia/English, daftar
   perintah suara; aksi "Kirim email" **selalu** minta konfirmasi.
8. **Perangkat Terhubung** — Jarvis di tengah, garis data bergerak ke
   telepon/laptop/jam tangan; kartu "Tambah perangkat" dengan kode pairing.
9. **Hologram 3D** — kubus wireframe berputar + kubus kuning di dalamnya
   berlawanan arah; dua tangan kiri-kanan; legenda: melebar = zoom, geser =
   putar, cubit ganda = reset.
10. **Beranda (Widget)** 1440×960 — SEMUA fitur sebagai widget: tengah orb +
    perintah suara terakhir + bar suara + hasil cari&analisis (chip dokumen +
    tombol Ringkas); kiri Briefing/Agenda/Email/Perangkat; kanan
    Diagnostik/Rumah pintar/saran proaktif/Keamanan; tengah-bawah Hologram
    mini, Dikte, Gestur (tangan memilih Jadwal); atas bar status
    ("Terverifikasi: Adi", chip Mode Suara + Gestur aktif, waktu).
    Widget = versi ringkas; isi lengkap tetap di artboard masing-masing.
11. **Mode Fokus** — layar bersih + orb besar + "MODE FOKUS" + transkrip
    ("Jarvis, tampilkan jadwal dan email."); widget masuk 3D dari kiri-kanan,
    melayang pelan; dock bawah tujuh widget (yang tampil disorot, lainnya
    dipanggil suara/cubit); "sembunyikan semua" kembali bersih.
12. **Atur Widget** — preset **Fokus / Kerja (aktif) / Santai / Semua**;
    pratinjau tata letak (widget diseret berpendar hijau, zona "Lepaskan di
    sini", ikon ubah ukuran); daftar 8 saklar widget (Dikte mati, sisanya
    hidup); perilaku: tampil saat dipanggil suara/gestur, sembunyi otomatis
    setelah 30 detik.
13. **Prototipe Widget (interaktif)** — perilaku nyala-mati nyata: preset
    (Fokus = Agenda+Email; Kerja = Briefing+Agenda+Email+Sistem+Perangkat;
    Santai = Rumah pintar+Hologram+Perangkat; Semua = 8); kolom ketik perintah
    dengan kata kunci tampilkan/buka/nyalakan/munculkan + sembunyikan/tutup/
    matikan/hilangkan/bersihkan + "tampilkan semua"/"sembunyikan semua" +
    "mode fokus"; balasan Jarvis; chip contoh; layar kosong berkata
    "Layar bersih. Ucapkan 'tampilkan jadwal'…".

## 3. Peta artboard → modul ui/ + kebenaran backend (kejujuran R13–R19)

| Artboard / widget | Backend yang ADA di repo | Status kebenaran |
|---|---|---|
| Suara + Gestur (2) | `core/gesture_os` + `hand_feed` + `voice_paint` + board 21/22 | ADA — "Diproses lokal" BENAR (kamera & pointer lokal); transkrip suara LEWAT CLOUD (Gemini) — chip akurasi & "transkrip langsung" tidak boleh mengklaim lokal |
| Status tangan 3-state + setelan gaya (3) | `hand_feed`, `voice_preview`, `gesture_bridge` | ADA; setelan gaya visual (kerangka/titik/mati) = flag config BARU; indikator kamera sudah ada di board 21 |
| Diagnostik (4, 10) | `hud_metrics.MetricsSampler` (CPU/RAM, psutil) | CPU+RAM ADA; **baterai/jaringan belum diukur** — baris tak terukur harus menyatakan "belum terukur" |
| Rumah pintar (4, 10) | — TIDAK ADA | kartu tak boleh menyalaikan apa pun: hanya **halaman jujur** (daftar perangkat contoh + "belum ada backend perangkat") ATAU dihapus — PUTUSKAN |
| Proaktif (4, 10) | `core/suggestion_quota.py`, `presence_mode` | ADA — saran dari quota/policy, tombol Buka sekarang/Nanti bisa nyata |
| Cari & analisis (4, 10) | `core/visual_content.py` (board 23), `gemini` | ADA — chip dokumen + Ringkas = alur visualize_data yang sudah ada |
| Verifikasi + Izin (5) | `core/voice_auth.py`, `action_gate`, izin di panel | Sidik suara ADA; **wajah TIDAK ada** — baris wajah jujur "belum tersedia"; log aktivitas: `core/audit_activity.py` ADA (catat sumber suara/gestur) |
| Briefing Pagi (6, 10) | `core/briefing.py` + `plugins/morning_brief.py` | ADA — putar ringkasan = TTS yang sudah ada |
| Dikte (7, 10) | `ui/desktop_tools.py` (dikte di halaman Alat) | ADA; "Kirim email" konfirmasi ganda sudah jadi kontrak |
| Perangkat Terhubung (8, 10) | `core/phone_pairing.py` + dashboard server | ADA — kode pairing sekali pakai + `/login` nyata; jam tangan = belum ada | 
| Hologram 3D (9, 10) | — TIDAK ADA backend 3D | kubus wireframe 2D terproyeksi (QPainter) JUJUR bisa dibuat (data contoh dinyatakan); zoom/putar gestur = belum ada di policy pointer — legenda mengikuti yang benar-benar berjalan |
| Beranda Widget (10) | semua di atas + `main_surface` | kerangka widget engine BARU di kolom ambient |
| Mode Fokus (11) | `presence_mode` (quiet/focus), reduce_motion | ADA — mode fokus bisa jadi state surface, dock = nav pill generasi-2 |
| Atur Widget (12, 13) | `memory.config_manager` | preset + saklar = config BARU (pola `_save_flag`); auto-hide 30 s = timer nyata |

## 4. Keputusan kejujuran yang diusulkan (mengikuti R13–R19)

1. Widget tanpa backend (Rumah pintar) TIDAK digambar hidup: kartu menyatakan
   "belum ada perangkat terhubung" atau tidak diaktifkan di preset mana pun.
2. Hologram: render kubus wireframe 2D-lokal diperbolehkan sebagai **hiasan
   data contoh yang dinyatakan** ("pratinjau, data contoh"); tak ada yang
   mengklaim membaca data sungguhan.
3. "Diproses lokal" hanya untuk kamera/gestur; suara→Jawaban tetap jujur
   ("melalui layanan Gemini" bila halaman menyebutnya).
4. Diagnostik hanya menampilkan yang benar-benar diukur sampler.
5. Verifikasi wajah tidak diklaim; cincin hijau hanya untuk sidik suara.
6. Log aktivitas menandai sumber (suara/gestur/teks) dari data nyata.

## 5. Urutan adopsi yang disarankan (setiap langkah: ruff + pytest terarah +
full suite 2× + capture boot vs artboard + i18n id/en)

1. **Bahasa desain gen-2** — tokens palet/kaca baru di modul gaya sendiri
   (`ui/hud_style2.py` atau perluasan bertahap), TERAPKAN PERTAMA pada
   permukaan yang sudah punya backend: Beranda Widget di kolom ambient.
2. **Widget engine + Beranda (artboard 10)** — widget ringkas = kartu kecil
   dengan sumber nyata (Briefing, Agenda, Email, Diagnostik, Perangkat,
   Proaktif, Keamanan, Hologram-hias); saklar per widget tersimpan config.
3. **Mode Fokus + Atur Widget (11–13)** — preset, dock, auto-hide, kolom
   perintah kata kunci (parser lokal sederhana seperti prototipe).
4. **Status Tangan 3-state + setelan gaya (3)** — mudah, backend ada.
5. **Verifikasi + Izin (5)** — re-skin halaman keamanan dengan log sumber.
6. **Briefing/Dikte/Perangkat (6–8)** — widget ringkas + halaman penuh.
7. **Suara+Gestur organik (2)** — polish visual alur yang sudah berfungsi.

## 6. Yang sengaja TIDAK berubah sampai disuruh

- Gerbang, kejujuran, kontrak keyboard, konsep "explicit request" — semua
  aturan lama tetap berlaku di setiap permukaan baru.
- Generasi-1 (`design/redesign/`) tetap acuan untuk permukaan yang belum
  di-skin generasi-2.
