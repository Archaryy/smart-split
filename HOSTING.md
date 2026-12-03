# Hosting SmartSplit

Running it on your own PC needs none of this. Read on if you want a web address you can open
from any phone.

SmartSplit has two parts, hosted separately:

- **Backend**: the receipt reader (FastAPI + RapidOCR). It ships as a Docker image
  (`backend/Dockerfile`), so it runs on any host that runs containers.
- **Frontend**: static files (`frontend/dist`). Any static host works.

Status: the code paths below were tested by running the server outside Docker with the same
install steps, settings and start command as the Dockerfile. **The Docker image itself has not
been built yet**, so the first build is the first real test. Expect to fix small things.

## Choosing a free host

The backend is the hard part, because reading a receipt needs real CPU. Measured on this project:
one full CPU core needs about 1.4-1.9 s for an ordinary receipt photo and 2.7-3.5 s for a large
phone photo.

| Host | Free allowance (from its docs, checked 2 Dec 2026) | Fit for the backend |
| --- | --- | --- |
| [Google Cloud Run](https://cloud.google.com/run/pricing) | 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests a month; you choose CPU and memory | Best. About 3 CPU-seconds per receipt means thousands of receipts a month. A billing account is probably needed. Cold start of a few seconds. |
| [Koyeb](https://www.koyeb.com/docs/reference/instances) free instance | 512 MB RAM, 0.1 vCPU, scales to zero after about an hour idle | Weak. 0.1 vCPU is a tenth of a core, so my estimate is 15-35 s per receipt (not measured on Koyeb). Memory is tight too. |
| [Render](https://render.com/docs/free) free web service | Spins down after 15 minutes idle, about 1 minute to wake, 750 free hours a month. Its page does not state CPU or memory. | Check the CPU and memory it gives before relying on it. The wake-up delay is long. |

| Host (frontend) | Free allowance | Notes |
| --- | --- | --- |
| [Cloudflare Pages](https://developers.cloudflare.com/pages/platform/limits) | 500 builds a month, 20,000 files, 25 MiB per file | Plenty for this app. |
| Netlify, Vercel | Not checked | `netlify.toml` is included; Vercel detects Vite by itself. |

My recommendation: **Cloud Run for the backend, Cloudflare Pages or Netlify for the frontend.**
Hosts change their free plans often, so check each page before you commit.

## Backend settings

Set these as environment variables on the host. The Docker image already sets sensible values
for a small host; the first four are the ones you may want to change.

| Variable | Image default | What it does |
| --- | --- | --- |
| `OCR_THREADS` | your CPU count (up to 8) | Set to the CPUs your host really gives you. Containers often report the whole machine. |
| `OCR_MAX_SIDE` | `800` | Longest side the text finder works at. Lower uses less memory. Raise to `1280` with 1 GB or more if tiny print is missed. |
| `RATE_LIMIT_PER_MIN` | `10` | Receipts one visitor may send per minute. `0` turns it off. |
| `ALLOWED_ORIGINS` | any website | Set to your frontend's address so other sites can't use your backend from a browser. |
| `OCR_MEDIUM` | `0` | `1` adds a slower fallback model. Build the image with `--build-arg OCR_MEDIUM=1` so it is downloaded at build time. Needs more memory. |
| `PORT` | `8080` | Most hosts set this for you. |

Measured memory for the whole server (not just the reader) after three large phone photos:
about 365 MB with `OCR_MAX_SIDE=800` and about 480 MB with `960`, and 218 MB sitting idle. A
512 MB host works with `800`, with little spare room.

Accuracy at lower sizes was only checked on clean synthetic receipts, where every setting read
every amount. **Test with your own real receipts** before trusting `800`.

## Step 1: Try the container on your PC

You need Docker Desktop. From the project folder:

```powershell
docker build -t smartsplit-api backend
```

```powershell
docker run --rm -p 8080:8080 smartsplit-api
```

Open `http://127.0.0.1:8080/api/health`; it should say `healthy`. Then run the frontend against it
and read a receipt:

```powershell
cd frontend; $env:VITE_API_URL = "http://127.0.0.1:8080"; npm run dev
```

If the build fails, the message says which step; the likely ones are installing the packages and
the line that loads the models.

## Step 2: Deploy the backend to Cloud Run

Create a Google Cloud project, enable billing, and install and sign in to the `gcloud` tool
(`gcloud auth login`). Then, with your own project ID:

```powershell
gcloud config set project YOUR_PROJECT_ID
```

```powershell
gcloud run deploy smartsplit-api --source backend --region us-central1 --memory 1Gi --cpu 2 --concurrency 1 --max-instances 2 --timeout 120 --allow-unauthenticated --set-env-vars "OCR_THREADS=2,OCR_MAX_SIDE=1280"
```

Answer yes when it offers to enable services. The first build takes several minutes. It prints a
**Service URL** ending in `.run.app`; keep it.

- `--max-instances 2` is your real spending cap. Rate limiting is only basic protection: a
  determined person can fake the address it counts by, so don't treat it as a security wall.
- `--concurrency 1` because one receipt is read at a time per instance.
- `us-central1` is the region the free tier is documented for. A nearer region may price differently.
- After deploying, open Billing, then Budgets and alerts, and create a small budget with email
  alerts. A budget only warns you; it does not stop spending.

Check it, with your own URL:

```powershell
Invoke-RestMethod "https://YOUR-SERVICE-URL/api/health"
```

## Step 3: Host the frontend

The frontend needs to know your backend's address when it is built. Use the Service URL from
step 2, without a trailing slash.

On **Netlify or Cloudflare Pages**, connect the repository and use these settings (`netlify.toml`
already holds them for Netlify):

- Root directory: `frontend`
- Build command: `npm run build`
- Output directory: `dist`
- Node version: 22
- Environment variable: `VITE_API_URL` = your Service URL

Or build on your PC and upload the folder:

```powershell
cd frontend; $env:VITE_API_URL = "https://YOUR-SERVICE-URL"; npm run build
```

Then upload `frontend/dist` through the host's dashboard.

## Step 4: Lock the backend to your site

Tell the backend to accept browser calls only from your frontend's address, written exactly as the
browser shows it (`https://...`, no path, no trailing slash):

```powershell
gcloud run services update smartsplit-api --region us-central1 --update-env-vars "ALLOWED_ORIGINS=https://YOUR-FRONTEND-ADDRESS"
```

## Step 5: Check it

- Read an ordinary receipt on the hosted site and note the time.
- Read one that needed a retry on your PC and note the time.
- In the Cloud Run console, open Metrics and check memory use. Close to the limit means raise
  `--memory`; far below means you can lower it.
- Leave it idle, then read a receipt. The extra delay is the cold start a first visitor sees.
- Open the site in Chrome, DevTools, then Application, and confirm the service worker registers
  (it only works over https).

## If something goes wrong

| What you see | Likely cause | What to do |
| --- | --- | --- |
| A CORS error in the browser console | `ALLOWED_ORIGINS` doesn't match the site's address exactly, or the site was built without `VITE_API_URL` | Fix the address (no trailing slash, https), or rebuild with the variable set |
| "Too many receipts in a short time" | The rate limit | Wait a minute, or raise `RATE_LIMIT_PER_MIN` |
| "We couldn't read this receipt" only when hosted | Out of memory or time | Check the host's logs for a memory message; raise memory or lower `OCR_MAX_SIDE` |
| Every read is slow | Too few CPUs, or `OCR_THREADS` is more than the CPUs you have | Set `OCR_THREADS` to the real CPU count, or pick a host with more CPU |
| The container fails to start | The models failed to load | Run the image locally (step 1) and read the log |
