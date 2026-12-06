# TTML Lyrics Downloader

Mengunduh lirik **word-by-word** berformat TTML untuk koleksi musik lokal, lalu
menyimpannya sebagai `<nama-lagu>.ttml` di sebelah file audio. Format sidecar ini
langsung dibaca oleh [Sonora](https://sonorahq.org) dan player yang mendukung
TTML word-level.

Sumber lirik: **[lrc.red](https://lrc.red)** (dulu Binimum), katalog lirik gaya
Apple Music. Hanya lirik **word-level** yang diunduh. Lirik line-level tidak
ditulis karena biasanya sudah tertanam di tag file musik dan sidecar line-level
justru bisa menimpa lirik yang lebih baik.

## Persyaratan

- Python 3.10+
- Koneksi internet
- `uv` untuk install/build (disarankan)

## Instalasi global dengan uv

Dari source:

```bash
git clone https://github.com/bratayudha07/ttml-downloader.git
cd ttml-downloader
uv tool install .
```

Atau build dulu, lalu install wheel-nya:

```bash
uv build
uv tool install dist/ttml_downloader-1.1.0-py3-none-any.whl
```

Setelah itu command `ttml-downloader` bisa dipanggil dari mana saja:

```bash
ttml-downloader --help
ttml-downloader ~/Music
```

Tanpa install permanen:

```bash
uvx --from . ttml-downloader ~/Music
```

Update setelah mengubah kode:

```bash
uv tool install --force .
```

## Penggunaan

```bash
ttml-downloader ~/Music
ttml-downloader ~/Music --dry-run
ttml-downloader ~/Music --force
ttml-downloader ~/Music --workers 1
```

Contoh:

```bash
ttml-downloader ~/Music --dry-run
```

Output:

```text
TTML Lyrics Downloader (lrc.red, word-level)

Scanning music directory: /home/user/Music
Found: 120 tracks

[1/120] Uptown Funk
      lrc.red: Word-level match (score 93)
      Downloaded: Uptown Funk.ttml
...
```

## Cara kerja

1. Scanner menelusuri folder musik (`FLAC`, `MP3`, `M4A`, `AAC`, `OGG`, `OPUS`, `WAV`).
2. Metadata dibaca dengan `mutagen`: judul, artis, album, durasi, dan ISRC.
3. lrc.red dicari lewat `https://lrc.red/api/v1`:
   - ISRC lebih dulu bila tersedia.
   - Lalu `track` + `artist` + `duration`.
   - Jika album tidak cocok, request diulang tanpa album.
4. Kandidat difilter hanya `timing_type` word/syllable.
5. Kandidat diberi skor berdasarkan ISRC, judul, artis, album, dan durasi.
6. File TTML diunduh, divalidasi XML, lalu dicek benar-benar punya
   `<span begin="...">` per kata.
7. File disimpan atomik sebagai `<nama-lagu>.ttml`.

File `.ttml` yang sudah ada tidak ditimpa kecuali memakai `--force`.

## Aturan pakai lrc.red

lrc.red gratis, tetapi meminta setiap client:

1. Mengirim User-Agent yang menyebut nama aplikasi, link, dan email kontak.
2. Mencantumkan credit dan link balik ke [lrc.red](https://lrc.red) di mana pun
   datanya ditampilkan.

Default User-Agent projek ini:

```text
ttml-downloader/1.1.0 (+https://github.com/bratayudha07/ttml-downloader; robbihamdi@mail.uinssc.ac.id)
```

Ganti kontak bila perlu tanpa mengubah kode:

```bash
export TTML_DOWNLOADER_CONTACT="https://github.com/username/repo; email@example.com"
```

Hormati rate limit. Gunakan `--workers 1` atau `--workers 2` untuk koleksi besar.

## Argumen CLI

| Argumen | Keterangan |
|---|---|
| `music_dir` | Folder musik root |
| `--dry-run` | Simulasi tanpa menyimpan file |
| `--force` | Timpa `.ttml` yang sudah ada |
| `--provider` | Provider (default `lrcred`) |
| `--workers` | Jumlah worker paralel (default 2) |
| `--min-score` | Skor minimum kecocokan (default 70) |
| `--min-gap` | Ambang hasil ambigu (default 5) |
| `--timeout` | Timeout HTTP detik (default 20) |
| `--retries` | Jumlah retry (default 3) |
| `--version` | Tampilkan versi |

## Development

```bash
uv sync
uv run pytest
uv build
```

## Catatan

- File musik asli tidak pernah diubah.
- Hanya TTML word-level yang ditulis.
- Hasil unduhan divalidasi sebagai XML TTML dan wajib punya timing per kata.
- Projek ini tidak berafiliasi dengan Apple Music atau lrc.red.
