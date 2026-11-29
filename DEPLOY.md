# Deploying to Vercel

The whole app — React UI **and** FastAPI `/api/*` — deploys as **one Vercel
project** and one Python function. No separate backend, no external vector DB,
no model download at runtime.

## What is configured

- `vercel.json` selects the FastAPI preset, builds the Vite frontend, and lets
  Vercel install/optimize the Python bundle. A custom install command would
  disable that optimization and exceed the 225 MB function-size limit.
- `main.py` is the root FastAPI entrypoint Vercel looks for.
- `requirements.txt` contains runtime-only dependencies. PyTorch, ChromaDB, the
  crawler, and test packages live in `requirements-dev.txt`.
- `backend/app/rag/assets/minilm-onnx/` contains the bundled ONNX MiniLM model.
- `data/processed/vectors.npz` contains the 46 committed document vectors.

## First deployment

1. Push the latest commit to GitHub.
2. In Vercel, import `https://github.com/up9213-svg/Growwchatbot.git`.
3. Use these project settings:

   | Setting | Value |
   |---|---|
   | Root Directory | leave blank (repository root) |
   | Framework Preset | FastAPI (set by `vercel.json`) |
   | Node.js Version | 20.x |
   | Python Version | 3.12 (from `.python-version`) |
   | Build Command | overridden by `vercel.json` |
   | Install Command | leave default (Vercel-managed Python install) |

4. Add environment variables in **Project Settings → Environment Variables**:

   | Name | Value | Required |
   |---|---|---|
   | `GROQ_API_KEY` | your Groq key | Optional; enables section-level synthesis |
   | `GROQ_MODEL` | `qwen/qwen3.8-27b` | Recommended |
   | `CORS_ORIGINS` | `https://<your-project>.vercel.app` | Optional for same-origin UI |

5. Deploy. The build installs Python dependencies, then runs
   `npm --prefix frontend ci && npm --prefix frontend run build`.

## Verify

Open:

- `https://<your-project>.vercel.app/` — chat UI
- `https://<your-project>.vercel.app/api/health` — should report `status: ok`,
  `chunk_count: 46`, and `embedding_model: all-MiniLM-L6-v2`
- `https://<your-project>.vercel.app/api/chat` — POST
  `{"message":"expense ratio HDFC Flexi Cap"}`; expect `0.74%` and one Groww citation

## If you see “This page doesn't exist”

That was the symptom of deploying the repository before the Vercel entrypoint
existed: Vercel had no Python function and no root build output. Fix it by:

1. Confirm the deployment commit contains `vercel.json`, `main.py`,
   `requirements.txt`, and `data/processed/vectors.npz`.
2. Confirm **Root Directory** is the repository root, not `frontend`.
3. Redeploy with **Clear build cache** enabled once.
4. Check the build log: it should show the frontend `vite build` output and a
   Python function from `main.py`.

## Runtime notes

- Cold start loads the 90 MB ONNX model, typically a few seconds. Warm requests
  are well under a second; Groq synthesis adds ~0.4–1.8 s when used.
- The function has `maxDuration: 60`. This is ample for the extractive path and
  normal Groq calls.
- Keep `installCommand` unset. Vercel must optimize the Python bundle; a plain
  `pip install` bundle is too large because of ONNX Runtime and the 90 MB model.
- The filesystem is read-only at request time. No index rebuild happens on
  Vercel — `scripts/build_index.py` is a local maintenance command only.
- Never add `GROQ_API_KEY` to `vercel.json` or commit `.env`. Use Vercel's
  encrypted environment variables and rotate the key if it is ever exposed.
