# SmartSplit

Snap a photo of a receipt, check what was read, and split the bill between friends.

SmartSplit reads the items, tax, service charge and totals from a receipt photo, then lets you
say who ordered what. Tax, fees and discounts are shared in proportion, and every share adds up
to the exact bill. It runs entirely on your own machine: the receipt reader is a local OCR model, so
nothing is sent to a third-party service.

## Features

- **Reads real receipts.** Works from photos, screenshots and scans, including tilted, faint or
  blue-ink prints. Handles Indonesian and English receipts, `Rp` and other currencies, and layouts
  like `2 x 15.000`, quantity columns, numbered items and wrapped totals.
- **Checks its own work.** Compares the items against the printed subtotal and total and tells you
  whether they match, and flags lines it was unsure about.
- **Fix mistakes easily.** Edit any item or amount, or correct the raw text and read it again.
- **Splits fairly.** Add people, tick what each person ordered (shared items split equally), and see
  each person's total with a per-item breakdown. Tax and fees can be "already in the prices".
- **Works on a phone.** Mobile-first layout, a "Take photo" button, large photos shrunk before
  upload, and installable as a home-screen app (PWA).

## How it works

```
photo ──► OCR (RapidOCR) ──► layout-aware parser ──► review screen ──► split
```

1. The backend runs a fast OCR model first (a few seconds). If the result doesn't look
   trustworthy (items missing, or they don't add up to the printed total) it retries with a
   contrast-boosted image, then with a slower, more accurate model, and keeps the best attempt.
2. The parser groups the OCR text into rows by position, de-skews tilted photos, finds items and
   amounts, and recognises totals, tax, service, discounts and rounding from English and
   Indonesian keywords.
3. The React app lets you review and correct the result, then split it.

## Requirements

- Python 3.11
- Node.js 20.19 or newer (22 recommended)
- The defaults are chosen for hosts with 512 MB of RAM (see Settings). The fast OCR models come
  with the Python package, so there is nothing extra to download. The slower fallback models are
  off by default.

## Getting started

### 1. Start the backend

From the `backend` folder:

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\Activate.ps1
```
```powershell
pip install -r requirements.txt
```
```powershell
uvicorn app.main:app --port 8000
```

Check it's up at <http://127.0.0.1:8000/api/health>.

### 2. Start the app

In a second terminal, from the `frontend` folder:

```powershell
npm install
```
```powershell
npm run dev
```

Open <http://localhost:5173>, upload a receipt photo, and go.

### Trying it on your phone

Put the phone on the same Wi-Fi as your computer, find your computer's IP address, and run:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
```powershell
$env:VITE_API_URL = "http://YOUR-PC-IP:8000"; npm run dev -- --host
```

Then open `http://YOUR-PC-IP:5173` on the phone. You may need to allow ports 8000 and 5173 through
the Windows firewall. Installing it as a home-screen app needs `https`, but everything else works.

## Settings

All optional.

| Variable | Where | What it does |
|---|---|---|
| `VITE_API_URL` | frontend (build/dev time) | Backend address. Default `http://127.0.0.1:8000`. |
| `ALLOWED_ORIGINS` | backend | Comma-separated sites allowed to call the API. Default: any. |
| `SMARTSPLIT_KEEP_UPLOADS` | backend | Set to `1` to keep uploaded photos in `backend/uploads` (they are deleted after reading by default). |
| `OCR_THREADS` | backend | CPU threads for OCR. Default: `2` (`1` on a single core). Set it to the CPUs a host really gives you. |
| `OCR_MAX_SIDE` | backend | Longest side, in pixels, the text finder works at. Default `800`. Lower is faster and uses less memory; raise it if tiny print is missed. |
| `OCR_MEDIUM` | backend | Set to `1` to also try a slower, more accurate model on hard photos. Needs more memory and a one-time download. Default `0`. |

Measured on a 1500 x 2126 photo with 2 CPUs (peak memory / time per receipt): no limit 811 MB / 3.0 s,
`OCR_MAX_SIDE=1280` 522 MB / 1.9 s, `OCR_MAX_SIDE=960` 335 MB / 1.6 s. On a host with 512 MB of
memory, keep the defaults and set `OCR_THREADS` to the real CPU count. With 1 GB or more,
`OCR_MAX_SIDE=1280` and `OCR_MEDIUM=1` favour accuracy. Check accuracy on your own receipts.
Uploads over 16 megapixels are rejected.

With `OCR_MEDIUM=1`, to download the fallback model ahead of time (for example while building a container), run
`python prefetch_models.py` from the `backend` folder. If it cannot be downloaded, the app keeps
the result from the fast model instead of failing.

## Tests

```powershell
cd backend; .venv\Scripts\python.exe -m unittest discover -s tests
```
```powershell
cd frontend; npm test; npm run lint
```

The parser tests include real OCR output from receipt photos in `backend/tests/fixtures/`.
If a receipt reads badly, saving its OCR text there as a new fixture is the best way to fix it
for good.

## Project layout

```
backend/
  app/
    api/routes/receipts.py      upload, analyze and re-read-from-text endpoints
    services/
      ocr_service.py            RapidOCR (ONNX) wrapper, small and medium models
      image_enhance.py          contrast/denoise variants for faint photos
      receipt_pipeline.py       retry logic: cheapest attempt first, keep the best
      receipt_parser.py         turns OCR text into items, totals, tax, date, currency
  tests/                        parser and pipeline tests plus real OCR fixtures
frontend/
  src/
    components/                 uploader, review screen, split screen, stepper
    utils/                      money formatting, split math (with tests), photo resizing
  public/                       PWA manifest, service worker, icons
```

## Limitations

- Best on printed receipts. Handwriting and very blurry photos won't read well.
- Item names that wrap onto a second line lose the second line, and OCR typos in names (for
  example a letter hidden by a thumb) still happen. The review screen is there to fix these.
- On a CPU, ordinary receipts take a second or two. A hard one that needs the slower fallback
  model takes noticeably longer.
- Items are split per line, not per portion (for example "3 skewers, 2 for me").
- There is no sign-in or saved history; nothing is stored between visits.

## License

[MIT](LICENSE)
