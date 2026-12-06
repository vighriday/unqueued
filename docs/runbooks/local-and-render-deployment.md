# Local & Render Deployment Runbook

## 1. Local Development & Verification

```bash
uv sync --dev
uv run python scripts/import_catalog.py --build-vectors
uv run python scripts/run.py
```

`scripts/run.py` handles:
1. Checking/rebuilding `data/catalog.db` and `data/catalog_vectors.npz` if missing.
2. Building `frontend/` (`npm ci && npm run build` or `npm run build`) when `frontend/package.json` exists unless `--no-build` is passed.
3. Launching `uvicorn backend.api:app --host <UNQUEUED_HOST> --port <UNQUEUED_PORT> --workers 1`.

## 2. Render Free Web Service Deployment

**Live instance:** https://unqueued.onrender.com (health: https://unqueued.onrender.com/api/v1/health).

Deploy with a Render **Blueprint**: New → Blueprint → connect the repository → apply. Render reads `render.yaml`, creates one web service and redeploys on every push to `main`. `RENDER_EXTERNAL_URL` is added to the allowed request origins automatically.

Render configuration is defined in `render.yaml`:
- **Python**: `3.12.9`
- **Build Command**: installs `requirements.txt`, builds `frontend/` if present, and runs `python scripts/import_catalog.py --build-vectors` so the ONNX model and precomputed catalog vectors are baked directly into the build artifact.
- **Start Command**: `python scripts/run.py --no-build` (automatically binds `$PORT` provided by Render on `0.0.0.0`).
- **Health Check**: `GET /api/v1/health`.

### Free Tier Caveats
- Render free instances sleep after `15` minutes of inactivity (cold start includes loading `BAAI/bge-small-en-v1.5` into memory). Keep the live instance awake with an uptime monitor: an HTTP(s) monitor on `https://unqueued.onrender.com/api/v1/health` every `5` minutes works with the default method, since the route answers both GET and HEAD with `200` (HEAD has no body). A keyword monitor for `"ready":true` needs GET, because it reads the body. One always-on free service uses about 720 of the 750 free instance-hours per month, so keep it the only free service in the workspace.
- Outbound standard SMTP ports are blocked on free web services; Unqueued's HTTP API uses in-process `.eml` MIME capture and requires zero outbound SMTP.
- If the target container faces strict RAM limits during model load, set `UNQUEUED_RANK_MODE=lexical` to operate cleanly in zero-ONNX lexical mode (`rankMode: "lexical"`).

## 3. Operator-Only Local Self-Test

To validate real RFC 5322 `.eml` delivery against your own mailbox from a local machine:
```bash
uv run python scripts/self_test.py --eml path/to/captured.eml --dry-run
uv run python scripts/self_test.py --eml path/to/captured.eml --confirm-self-send
```
Credentials live solely in local `.env` (ignored by Git) and are never exposed to the FastAPI process.
