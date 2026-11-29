# Rekomendasi Redesign GUI — Artboard Acuan Baru

**Status: PROPOSAL VISUAL — belum diimplementasi, belum mengubah satu baris kode.**
Enam artboard di folder ini (`design/redesign/artboard-*.png`) adalah acuan
redesign yang dibuat baru karena generasi sebelumnya salah acuan. Semua
artboard memakai **satu jangkar gaya**: `artboard-desktop-ambient.png`
(dipilih pengguna). Artboard lain digambar dari jangkar itu sebagai referensi,
sehingga set ini satu bahasa visual.

---

## 1. Bahasa desain (satu kunci untuk semua permukaan)

| Elemen | Keputusan |
|---|---|
| Dasar | Navy-hitam pekat + grid halus + vignette lembut |
| Permukaan | Kaca gelap tembus (glass), garis rambut 1px, radius kartu 12 |
| Aksen | **Satu** biru elektrik — dipakai untuk: mode aktif, fokus, titik status sehat, tombol utama |
| Warna status | Biru = sehat/selesai · Amber = menunggu/perhatian · Merah = berisiko/gagal · Abu = tidak tersedia |
| Orb | Pusat kehadiran — desktop ambient, dan reaktif (cincin waveform) di mode suara |
| Tipografi | Sans-serif geometris; **label bahasa Indonesia** di seluruh artboard |
| Ritme | Skala jarak 4/8/12/16; pitch baris yang sudah hidup di kode (72/62) dipertahankan |
| Tema terang & kontras tinggi | Properti palet yang sama (bukan desain kedua) — mengikuti prinsip R9/R21 yang sudah diadopsi kode |
| Kejujuran | Slot kosong digambar, titik status jujur (Mikrofon "Tidak terdeteksi" = amber, bukan hijau), tanpa Mode Tamu, tanpa kontrol tanpa backend |

## 2. Keenam artboard dan apa yang berubah dari kondisi sekarang

1. **`artboard-desktop-ambient.png`** — desktop utama: orb besar di kiri,
   command bar melayang dengan garis aksen di bawahnya, panel kendali 460×660
   di kanan. *Yang berubah:* komposisi dua-kolom yang jelas (orb = kehadiran,
   panel = kendali), kartu aksi cepat dua baris (judul + subjudul), deretan
   izin dengan titik status.
2. **`artboard-tray-panel.png`** — panel baki 460×660: header + chip status,
   segmen mode, lima pil nav, AKSI CEPAT (2 kartu), IZIN (3 baris status),
   bidang perintah + tombol kirim bulat biru. *Yang berubah:* pil nav memakai
   ikon, kartu aksi dua baris, baris izin dalam satu kartu.
3. **`artboard-voice-mode.png`** — overlay suara layar penuh: orb reaktif dengan
   cincin waveform, badge "Mendengarkan…", kartu transkrip dengan label
   "Transkrip langsung", meter level, empat tile aksi. *Yang berubah:* level
   meter eksplisit, kartu transkrip sebagai komponen, badge sesi di pojok.
4. **`artboard-command-bar.png`** — command bar + menu saran + kartu aktivitas:
   saran pertama disorot dengan badge kunci **Enter**, aktivitas gerbang dengan
   ikon per-baris, titik status, cap waktu, dan legenda. *Yang berubah:* badge
   Enter pada saran terpilih, legenda status di bawah aktivitas.
5. **`artboard-security.png`** — halaman Keamanan: tiga kartu tingkat risiko
   (dengan hitungan), kartu **Verifikasi Suara** dengan chip "Terverifikasi",
   aktivitas gerbang, dan kartu **CATATAN** yang menyatakan Mode Tamu dihapus.
   *Yang berubah:* verifikasi suara naik menjadi kartu sendiri; kejujuran
   kehadiran tetap digambar.
6. **`artboard-memory.png`** — halaman Memori: pencarian, baris baris dengan
   chip kategori + dua tombol kecil (riwayat/ekspor), kartu detail terbuka
   (Isi/Sumber/Terakhir diubah), tombol Lupakan/Ekspor, footer "Tambah memori",
   catatan "tersimpan lokal". *Yang berubah:* detail jadi kartu ekspansi dalam
   alur, bukan halaman terpisah.
7. **`artboard-plugins.png`** — halaman Plugin: header dengan hitungan
   "15 dari 18 plugin aktif" + pil "Muat ulang", baris baris plugin dengan
   glyph, nama·versi, chip tingkat (aman/sedang/berisiko), chip izin kecil,
   dan saklar; "dan 3 plugin lagi"; kartu kejujuran "Izin dideklarasikan,
   bukan sandbox". *Yang berubah:* chip izin kecil di tiap baris dan tingkat
   berwarna — data yang sudah ada di manifest kini terlihat di satu pandang.
   Saklar sesuai aturan loader: plugin berizin default OFF.
8. **`artboard-plugin-permission.png`** — dialog konfirmasi izin di atas
   permukaan yang diredupkan: chip "berisiko", "Aktifkan Terminal trading?",
   tiga baris izin dengan ikon + deskripsi (Jaringan/Berkas/Sistem), catatan
   kejujuran, tombol Batal/Aktifkan. *Yang berubah:* deskripsi per izin
   (kini satu baris poin), chip tingkat berwarna, footnote yang sama dengan
   halaman.
9. **`artboard-routines.png`** — halaman Rutinitas: daftar rutinitas dengan
   jadwal + chip status + saklar, **builder satu baris** (input jadwal →
   pratinjau terurai → Simpan/Batal). *Yang berubah:* builder selalu terlihat
   sebagai kartu, bukan tombol ke halaman lain.
10. **`artboard-history.png`** — Riwayat: pencarian transkrip, kartu
    **RINGKASAN HARI INI** dengan chip "Ringkasan, bukan transkrip", baris
    audit berikon dengan titik status + jam, strip **Urungkan** dengan sisa
    waktu. *Yang berubah:* ringkasan sesi tampil di halaman (bukan hanya
    tercarri), undo terlihat dengan batas waktunya.
11. **`artboard-tools.png`** — Alat: papan klip, **Isi form** (URL + 3 nilai +
    "Tinjau & terapkan"), Dikte & baca layar. *Yang berubah:* tiga alat pada
    satu halaman dengan kejujuran masing-masing.
12. **`artboard-gate-confirm.png`** — **gerbang konfirmasi dua tahap** sebagai
    banner: chip BERISIKO, strip perintah monospace, Langkah 1 Periksa →
    Langkah 2 Konfirmasi (merah) + chip hitung mundur. *Yang berubah:* dua
    tahap digambar eksplisit sebagai urutan, bukan satu tombol.
13. **`artboard-onboarding.png`** — Onboarding langkah izin mikrofon: progres
    4 segmen (Kunci · Mode · Izin · Selesai), status izin sistem, tombol
    "Buka pengaturan sistem" + "Saya setuju, lanjutkan". *Yang berubah:*
    status izin OS yang tak bisa dibaca **dinyatakan**, tidak dipalsukan.
14. **`artboard-voice-verification.png`** — pendaftaran **Verifikasi Suara**
    (§5.1): 3 sampel berstatus, meter langsung pada sampel ketiga, strip
    "Putar cek", catatan **pengulang gema** (suara JARVIS ditolak), Hapus
    voiceprint / Selesaikan pendaftaran. *Yang berubah:* fitur §5.1
    mendapat artboard-nya sendiri, terpisah dari kartu status di Keamanan.

### UI per plugin (kartu hasil, bukan jendela terpisah)
Fakta repo: **tidak ada plugin yang membuka jendela Qt sendiri** — semuanya
menampilkan hasil sebagai kartu di permukaan JARVIS. Set artboard mengikuti
fakta itu; 15 plugin dikelompokkan 6 halaman keluarga:

15. **`artboard-plugin-notes.png`** — Catatan cepat + Catatan Obsidian
    (input baris, pencarian vault, "hanya menyentuh berkas yang kamu tunjuk").
16. **`artboard-plugin-trading.png`** — Opening range MT5 + Trading MT5
    (order dua tahap, chip berisiko) + Terminal baca-saja (tabel kutipan).
17. **`artboard-plugin-finance.png`** — Harga pasar + Konversi mata uang
    (kurs referensi, "bukan sinyal").
18. **`artboard-plugin-communication.png`** — Gmail + Briefing pagi +
    Jadwal salat ("isi emailmu tidak dikirim ke mana pun").
19. **`artboard-plugin-work.png`** — Editor kode + Editor gambar +
    Peramban ruang kerja ("hanya URL yang kamu minta").
20. **`artboard-plugin-infra.png`** — Manajer SSH (host terverifikasi,
    perintah disetujui/ditolak) + Kamera keamanan ("tidak pernah menyimpan
    atau mengirim video").
21. **`artboard-gesture-control.png`** — overlay **gestur barehand** layar
    penuh: siluet tangan wireframe dengan landmark biru, kartu umpan balik
    ("Cubit → Klik pada tombol Kirim"), chip privasi **"Video tidak pernah
    disimpan atau dikirim"**, tiga tile gestur terikat (Telapak—Gulir,
    Cubit—Klik, Kepal—Kembali), dan kejujuran Windows/kamera. *Yang berubah:*
    umpan balik gestur-ke-aksi tampil langsung di overlay, bukan hanya di
    halaman peta.
22. **`artboard-gesture-map.png`** — halaman **Peta gestur**: tiga kartu
    pengikatan (gestur → aksi + "Ganti aksi"), grid AKSI TERSEDIA, catatan
    "Pemetaan disimpan lokal", kartu kejujuran kamera. *Yang berubah:*
    pengikatan menjadi kartu yang bisa dibaca, sesuai tiga gestur yang
    benar-benar didukung `core.gesture_binding`.
23. **`artboard-plugin-visual-data.png`** — kartu hasil **visualize_data**
    di permukaan ambient: grafik batang + tabel, strip sumber dengan chip
    amber **"sumber tidak diverifikasi"**, periode, dan kartu kejujuran
    "tidak mengarang angka, sumber, atau tanggal — tidak pernah mengeksekusi
    aksi atau trade". *Yang berubah:* satu-satunya plugin yang tampil di
    permukaan utama (`show_visual_content`) mendapat artboard-nya sendiri.

## 3. Peta implementasi (artboard → modul ui/ yang disentuh)

| Artboard | Modul yang berubah | Perkiraan skop |
|---|---|---|
| desktop-ambient | `orb_place`, `command_layout`, `main_surface`, `desktop_*` | Besar |
| tray-panel | `tray_pages.GEOMETRY`, `pages_paint`, `palette.PANEL` | Sedang |
| voice-mode | `voice_paint`, `voice_overlay`, `voice_wiring` | Sedang |
| command-bar | `command_paint`, `command_suggestions`, `command_accessibility` | Kecil–sedang |
| security | `pages_admin` (keamanan), `tray_paint` | Sedang |
| memory | `pages_memory`, `components` | Kecil–sedang |
| plugins | `pages_admin` (plugin rows), `plugin_labels`, `tray_paint` | Kecil–sedang |
| plugin-permission | `plugin_panel` (dialog), `components` | Kecil |
| routines | `pages_people` (rutinitas), `tray_paint` | Sedang |
| history | `history_panel`, `tray_paint`, `pages_*` (audit) | Sedang |
| tools | `pages_people` (alat), `clipboard_view`, `components` | Sedang |
| gate-confirm | `confirm_banner`, `confirmation_flow`, `components` | Kecil–sedang |
| onboarding | `setup_screen`, `mic_guidance`, `pages_admin` (installer) | Sedang |
| voice-verification | `pages_admin` (keamanan §5.1), `voice_*` | Sedang |
| plugin halaman keluarga (6) | `pages_admin`/`pages_people` (hasil plugin), `plugin_labels` | Sedang (per halaman) |
| gesture-control | `voice_overlay`/`hand_feed`, `gesture_*`, `voice_gesture_controls` | Sedang |
| gesture-map | `pages_people` (gestur), `gesture_binding` | Kecil–sedang |
| plugin-visual-data | `core/visual_content` pelapis, `main_surface`/`design_workspace` | Kecil–sedang |

Semua angka artboard → `ui/tokens.py` + `tray_pages.GEOMETRY` (disiplin R6
tetap berlaku: tidak ada angka piksel di halaman). Semua label baru lewat
`core/i18n.py` (id + en). Gerbang verifikasi tiap item: ruff + pytest terarah
+ **capture visual dari boot `main.py`** dibandingkan langsung dengan
artboard-nya (metode `design/capture_revisi_1.py`).

## 4. Urutan adopsi yang disarankan

1. Palet dulu (tokens warna + kaca/garis rambut) → semua permukaan ikut
   berganti kulit tanpa pindah widget.
2. Panel baki (artboard 2) — permukaan paling sering dibuka.
3. Command bar (4) → desktop ambient (1) → mode suara (3).
4. Halaman Keamanan (5), Memori (6), Plugin (7–8) dan Rutinitas (9).
5. Riwayat (10), Alat (11), gerbang konfirmasi (12), Onboarding (13),
   Verifikasi Suara (14).
6. Halaman keluarga plugin (15–20) — per halaman, mengikuti plugin yang
   paling sering dipakai lebih dulu.
7. Gestur barehand (21–22) — terikat perangkat Windows/kamera; artboard
   menuntun implementasi saat perangkat target tersedia.
8. Data visual (23) — kartu ambient, mengikuti palet tahap 1.

## 5. Yang sengaja TIDAK berubah

- Perilaku, gerbang konfirmasi, izin, dan semua aturan kejujuran R17.
- Kontrak keyboard R20 dan tab order.
- Angka yang sudah terukur di GEOMETRY yang tidak dipindah artboard.
- Katalog 21 kegagalan pre-eksisting tetap dianggap bukan bagian pekerjaan ini.
