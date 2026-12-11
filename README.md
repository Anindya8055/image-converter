# Image Converter

![Image Converter](docs/cover.jpg)


A fast, secure, self-hosted image/PDF conversion tool built with Flask and vanilla JS.
Supports drag-and-drop batch upload, live preview, format conversion, per-file rename,
progress polling, and single/ZIP download.

## Screenshots

**Drop images or PDFs**

![Drop images or PDFs](docs/screenshots/upload.jpg)

**Converted JPG to PNG, ready to download**

![Converted JPG to PNG, ready to download](docs/screenshots/result.jpg)

## Stack

Python 3.12+, Flask, Pillow, PyMuPDF, img2pdf, reportlab, vanilla HTML/CSS/ES6 (no
frontend framework).

## Supported conversions

| From | To |
|---|---|
| JPG/JPEG | PNG, WEBP, BMP, PDF |
| PNG | JPG, WEBP, BMP, PDF |
| BMP | PNG, JPG, WEBP, PDF |
| GIF | PNG, JPG, WEBP, PDF |
| TIFF | JPG, PNG, WEBP, PDF |
| WEBP | PNG, JPG, BMP, PDF |
| ICO | PNG, JPG, BMP |
| SVG *(requires `cairosvg`)* | PNG, JPG, WEBP, PDF |
| HEIC *(requires `pillow-heif`)* | PNG, JPG, WEBP, PDF |
| PDF | JPG, PNG (multi-page renders each page) |

Unsupported pairs are rejected with a 400 response before any conversion runs
(see `converters/conversion_matrix.py`).

## Local development

```bash
python -m venv venv
source venv/Scripts/activate   # Windows Git Bash; use venv\Scripts\activate.bat on cmd
pip install -r requirements.txt
cp .env.example .env            # adjust SECRET_KEY etc.
python app.py                   # http://127.0.0.1:5000
```

> **Windows note:** `PyMuPDF` pinned to an old patch version has no prebuilt wheel for
> Python 3.13 and needs Visual Studio to build from source. `requirements.txt` uses
> `PyMuPDF>=1.26`, which ships prebuilt wheels.

## Tests

```bash
python -m pytest -q
```

Covers content-sniffing validation, the conversion support matrix, filename
sanitization (including the space/parentheses download-mismatch regression), and a
full upload → convert → download integration flow through Flask's test client.

## Configuration

All configuration lives in `config.py`, sourced from environment variables (see
`.env.example`). Key settings:

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Flask session/CSRF signing key — set a real random value in production |
| `MAX_UPLOAD_SIZE_MB` / `MAX_FILES_PER_BATCH` | Upload limits |
| `FILE_RETENTION_MINUTES` / `CLEANUP_INTERVAL_MINUTES` | How long temp/converted files live before the background cleanup job purges them |
| `CORS_ALLOWED_ORIGINS` | Comma-separated origins allowed to call `/api/*` cross-origin (empty = same-origin only) |
| `TRUST_PROXY` | Set `True` when behind nginx/Apache so `X-Forwarded-*` headers are honored |

## Production deployment

### Docker

```bash
docker build -t image-converter .
docker run -p 8000:8000 --env-file .env image-converter
```

The container runs `gunicorn` via `gunicorn.conf.py` as a non-root user, with a
`/api/health` healthcheck baked in.

**Known constraint:** job and upload metadata are tracked in in-process memory
(`services/job_service.py`, `services/upload_service.py`), not a shared store. Keep
`GUNICORN_WORKERS=1` (the default) — scaling to multiple worker processes will cause
`/api/progress` polls to intermittently 404 depending on which worker handled
`/api/convert`. Scale concurrency via `GUNICORN_THREADS` instead. Move that state to
Redis/SQLite before running multiple workers or multiple container replicas.

### DigitalOcean droplet (plain Python + systemd + nginx, IP-only)

Templates for this are in `deploy/`: `image-converter.service` (systemd unit) and
`nginx-image-converter.conf` (nginx site config — currently set up to serve on the
droplet's bare IP with `server_name _;`, no domain, no SSL).

> No domain means no Let's Encrypt certificate, so this serves plain HTTP on the
> droplet's IP. That's fine to reach directly (`http://<droplet-ip>/`) for testing,
> but a page served over HTTPS (e.g. `https://fastclippingpath.com`) cannot embed an
> HTTP iframe or call an HTTP API — mixed content will be blocked by the browser.
> Point a subdomain at this droplet and run `certbot --nginx -d your-subdomain` later
> (swap `server_name _;` for the real hostname first) before embedding this into the
> live HTTPS site.

On a fresh Ubuntu droplet, as root:

```bash
# 1. System packages
apt update && apt install -y python3.12 python3.12-venv nginx git

# 2. Dedicated non-root user + app directory
useradd --system --create-home --shell /usr/sbin/nologin imageconverter
mkdir -p /var/www/image-converter
# upload/extract the project into /var/www/image-converter, or:
#   git clone <your-repo-url> /var/www/image-converter
chown -R imageconverter:imageconverter /var/www/image-converter

# 3. App setup (as the imageconverter user)
sudo -u imageconverter bash -c '
  cd /var/www/image-converter
  python3.12 -m venv venv
  venv/bin/pip install -r requirements.txt
  cp .env.example .env
'
# Edit /var/www/image-converter/.env: set a real random SECRET_KEY, FLASK_ENV=production,
# TRUST_PROXY=True. Leave CORS_ALLOWED_ORIGINS empty until this sits behind a real domain.

# 4. systemd service
cp deploy/image-converter.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now image-converter
systemctl status image-converter   # confirm it's active and listening on 127.0.0.1:8000

# 5. nginx reverse proxy
cp deploy/nginx-image-converter.conf /etc/nginx/sites-available/image-converter
ln -s /etc/nginx/sites-available/image-converter /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default   # avoid a conflicting default_server
nginx -t && systemctl reload nginx

# 6. Firewall
ufw allow OpenSSH && ufw allow 'Nginx Full' && ufw enable
```

Visit `http://<droplet-ip>/` to confirm it's live.

Deploying an update later: `git pull` (or re-upload changed files), then
`systemctl restart image-converter`.

Logs: `journalctl -u image-converter -f` for the process, plus the app's own
`logs/app.log` / `logs/error.log` inside the project directory.

### Reverse proxy / embedding on fastclippingpath.com

- Set `TRUST_PROXY=True` and have your proxy forward `X-Forwarded-For`,
  `X-Forwarded-Proto`, `X-Forwarded-Host`, and `X-Forwarded-Prefix` (if mounting under
  a sub-path like `/tools/image-converter`).
- If the tool is served from a different origin than the parent site and called via
  JS `fetch()`, set `CORS_ALLOWED_ORIGINS` to the parent site's origin(s).
- The CSP's `frame-ancestors` directive (`app.py`) already allows framing from
  `fastclippingpath.com` — update it if the embedding domain changes.
- Nginx should also enforce `client_max_body_size` matching `MAX_UPLOAD_SIZE_MB`.

## Project structure

```
routes/       HTTP layer only — request parsing, response shaping
services/     Orchestration: upload_service, convert_service, download_service, job_service
converters/   Pure conversion logic (image_converter, pdf_converter) + the declarative
              supported-conversions matrix
utils/        validator, file_helper, logger, cleanup, exceptions
models/       Dataclasses shared across services/routes (UploadedFile, ConversionJob, ...)
static/js/    api.js (fetch wrapper) + main.js (drag-drop, preview, progress polling)
```

## Logging

Rotating logs at `logs/app.log` (info+) and `logs/error.log` (error+). No `print()`
anywhere in the codebase.
