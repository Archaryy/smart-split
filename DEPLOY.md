# Deploying SmartSplit

SmartSplit has two parts, and they go in different places:

| Part | What it is | Where it can run |
|---|---|---|
| **App** (`frontend/`) | Static React app, installable as a PWA | Netlify (config included), GitHub Pages, any static host |
| **Reader** (`backend/`) | Python + OCR model (needs ~2 GB RAM) | A host that runs Docker/Python — **not** Netlify or GitHub Pages |

Netlify and GitHub Pages only serve static files, so they can't run the OCR backend.
Deploy the backend first, then point the app at it.

## 1. Deploy the backend (Docker)

`backend/Dockerfile` builds the API and downloads the OCR models during the build.

```powershell
cd backend
docker build -t smartsplit-api .
docker run -p 8000:8000 smartsplit-api      # quick local test
```

Use any host that runs a Docker web service (Render, Fly.io, Railway, Google Cloud Run,
Hugging Face Spaces, a VPS...). Plan for about **2 GB of RAM**; the smallest free tiers
(512 MB) are too small. Set these environment variables:

| Variable | Value |
|---|---|
| `ALLOWED_ORIGINS` | Your app's address, e.g. `https://smartsplit.netlify.app` (comma-separate several). Without it, any website can call your API. |
| `PORT` | Usually set by the host automatically. |
| `SMARTSPLIT_KEEP_UPLOADS` | Leave unset. Receipt photos are deleted right after they're read. |

When it's up, `https://YOUR-BACKEND/api/health` should answer `{"status":"healthy",...}`.

> The Dockerfile has not been built on the machine it was written on (no Docker there),
> so expect to fix small things on the first build.

### Free option: Hugging Face Spaces

Spaces runs Docker containers for free on a CPU tier with plenty of RAM, which makes it a
good fit for the OCR model. Free Spaces **sleep after a period of inactivity**; the first
request after that takes a minute or so while it wakes up. Check Hugging Face's current
free-tier limits before relying on it.

1. Make a free account at huggingface.co, then **New Space**: pick the **Docker** SDK
   ("Blank" template) and **Public** (or Private, if you prefer).
2. Clone the empty Space and copy the backend into it:

   ```powershell
   git clone https://huggingface.co/spaces/YOUR-NAME/smartsplit-api
   ```
   ```powershell
   robocopy backend smartsplit-api /E /XD .venv uploads tests __pycache__ /XF test_ocr.py
   ```
   ```powershell
   Copy-Item deploy\huggingface-space-README.md smartsplit-api\README.md
   ```
3. Push it (Hugging Face asks for your username and an access token with write
   permission, created under Settings → Access Tokens, as the password):

   ```powershell
   cd smartsplit-api; git add .; git commit -m "SmartSplit API"; git push
   ```
4. The Space builds the image (several minutes the first time). When it says **Running**,
   open `https://YOUR-NAME-smartsplit-api.hf.space/api/health`.
5. In the Space's **Settings → Variables and secrets**, add the variable `ALLOWED_ORIGINS`
   set to your Netlify address once you have it.

Your backend address for `VITE_API_URL` is `https://YOUR-NAME-smartsplit-api.hf.space`.

## 2. Deploy the app on Netlify

1. Push this repo to GitHub.
2. In Netlify: **Add new site → Import from Git** and pick the repo. Settings come from
   `netlify.toml` (base `frontend`, command `npm run build`, publish `dist`).
3. **Site settings → Environment variables:** add
   `VITE_API_URL` = `https://YOUR-BACKEND` (no trailing slash).
4. Deploy. Then put the Netlify address into the backend's `ALLOWED_ORIGINS`.

`VITE_API_URL` is baked in at build time, so redeploy after changing it.

GitHub Pages also works for the app, but the app lives in a subfolder and needs a base
path plus a workflow file; Netlify needs neither.

## 3. Install it on a phone

Open the Netlify address in the phone's browser (it must be `https`).

- **Android / Chrome:** tap **Install app** in the header (or the browser menu → Install).
- **iPhone / Safari:** tap **Share → Add to Home Screen**.

It then opens full-screen like an app, and **Take photo** uses the camera.
The app shell opens offline, but reading a receipt needs a connection.

## Trying it on your phone without hosting

On the same Wi-Fi: run the backend with `--host 0.0.0.0`, then start the app with
`VITE_API_URL=http://YOUR-PC-IP:8000 npm run dev -- --host` and open
`http://YOUR-PC-IP:5173` on the phone. Installing as an app needs `https`, but the page and
the photo button work. Allow ports 8000 and 5173 through the Windows firewall.

## Before sharing it publicly

- The API has no sign-in or rate limit, and each receipt costs real CPU time. Anyone with
  the address can use it. Fine for friends and family; add limits before anything wider.
- Receipt photos are sent to your backend and deleted after reading. They are never stored
  by the app's service worker.
