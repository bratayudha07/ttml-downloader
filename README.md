# TTML Lyrics Downloader

Mengunduh file lirik berformat TTML untuk seluruh koleksi musik lokal dari dua sumber:
1. Apple Music Lyrics melalui Binimum API
2. AMLL TTML Database

## Persyaratan
- Python 3.10+
- Koneksi internet untuk pencarian/pengunduhan lirik

## Instalasi
```bash
cd ttml-downloader
python -m pip install -r requirements.txt 2>/dev/null || python -m pip install mutagen requests rich
```
Atau gunakan pyproject:
```bash
pip install .
```

## Menjalankan
```bash
python lyrics_downloader.py ~/Music
python lyrics_downloader.py ~/Music --dry-run
python lyrics_downloader.py ~/Music --provider amll
python lyrics_downloader.py ~/Music --provider binimum
python lyrics_downloader.py ~/Music --provider amll,binimum
python lyrics_downloader.py ~/Music --force
python lyrics_downloader.py ~/Music --workers 2
```

## Cara kerja
- Scanner menelusuri folder musik secara rekursif untuk format yang didukung (FLAC, MP3, M4A/AAC, OGG, OPUS, WAV).
- Metadata dibaca menggunakan mutagen (TITLE, ARTIST, ALBUM, ALBUMARTIST, DURATION).
- Jika metadata kosong, nama file digunakan sebagai fallback.
- Pencarian menggunakan matching score berdasarkan judul, artis, album, dan durasi.
- Hasil ambigu tidak diunduh otomatis.
- Strategi provider default: AMLL -> Binimum (bisa diubah dengan --provider).
- Jika kedua menghasilkan lirik valid, kualitas timing (word/syllable) diprioritaskan.

## Catatan API
- Binimum merupakan perantara, bukan API resmi publik Apple Music.
- AMLL diakses melalui indeks repository `amll-dev/amll-ttml-db` yang diunduh dan dicache di `~/.cache/ttml-downloader`.
- Jangan menyalahgunakan atau melewati pembatasan akses.

## Output contoh
```
TTML Lyrics Downloader

Scanning music directory...
Found: 250 tracks

[1/250] Zankyou Sanka
      AMLL: Not found
      Binimum: Match found
      Downloaded: Zankyou Sanka.ttml
...
```

## Argumen CLI
- `music_dir` : folder musik root
- `--dry-run` : simulasi tanpa mengunduh
- `--force` : timpa .ttml yang sudah ada
- `--provider` : daftar provider (amll, binimum)
- `--workers` : jumlah worker paralel
- `--min-score` : skor minimum kecocokan (default 70)
- `--min-gap` : ambang ambigu (default 5)
- `--timeout` : timeout HTTP detik
- `--retries` : jumlah retry
- `--cache-dir` : direktori cache

## Catatan keamanan
- File musik asli tidak pernah diubah.
- File .ttml yang sudah ada tidak ditimpa kecuali --force.
- Konten yang diunduh divalidasi sebagai TTML/XML.

## Troubleshooting
- Jika Binimum mengembalikan 307/Cloudflare, pastikan User-Agent dikirim (sudah otomatis).
- Jika AMLL index gagal diunduh, periksa koneksi; cache lama digunakan bila tersedia.
- Jika hasil ambigu, cek album/durasi metadata untuk meningkatkan akurasi.
```

Put requirements? Not necessary but create requirements.txt perhaps.