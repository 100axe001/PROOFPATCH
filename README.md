# ProofPatch Prototype

Requirement-aware regression detection prototype (`proofpatch.py`) with a FastAPI web UI and REST API (`api.py`).

## Project Structure

- `proofpatch_prototype/proofpatch.py` — Core analysis engine and CLI (`analyze`, AST diffing, requirement tracing, differential execution).
- `proofpatch_prototype/api.py` — FastAPI backend serving the web UI and REST endpoints.
- `proofpatch_prototype/static/index.html` — Web interface served at `/`.
- `proofpatch_prototype/requirements.json` — Default approved requirement records and oracle test cases.
- `proofpatch_prototype/requirements.txt` — Python dependencies (`fastapi`, `uvicorn`).
- `proofpatch_prototype/sample/` — Sample `base/` and `head/` code directories for CLI testing.

## Prerequisites

- Python 3 (Python 3.10+ recommended)
- `pip`

## Setup

1. Navigate to the `proofpatch_prototype` directory:

   ```bash
   cd proofpatch_prototype
   ```

2. (Optional) Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

## Running the Project

### Option 1: Web UI & API Server (Recommended)

From inside `proofpatch_prototype/`:

```bash
python3 api.py
```

Or using `uvicorn` directly (with auto-reload during development):

```bash
uvicorn api:app --host 127.0.0.1 --port 8000 --reload
```

Once started:

- **Web UI:** [http://127.0.0.1:8000](http://127.0.0.1:8000)
- **Interactive API Docs (Swagger):** [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

#### Available Endpoints

- `GET /` — Web interface
- `GET /requirements` — Returns the default requirements from `requirements.json`
- `GET /examples` — Returns preset before/after code scenarios
- `POST /analyses` — Runs regression analysis on `{ "base_code": "...", "head_code": "...", "requirements": [...] }`
- `GET /analyses/{analysis_id}` — Retrieves a previously run analysis from in-memory storage

### Option 2: Command-Line Interface (CLI)

From inside `proofpatch_prototype/`, run `proofpatch.py` against the sample directories:

```bash
python3 proofpatch.py sample/base sample/head requirements.json
```

This prints a summary of changed functions, trace scores, and verdicts to the terminal and writes the full JSON output to `proofpatch_prototype/report.json`.

## Security Note

> **Demo only:** Submitted or analyzed code is executed locally in a Python subprocess with a 10-second timeout. Do not run untrusted code in production without proper sandboxing.
