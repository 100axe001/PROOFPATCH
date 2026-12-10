"""ProofPatch API prototype. Run: python api.py  ->  http://127.0.0.1:8000  (docs at /docs)

DEMO ONLY: submitted code is executed locally in a subprocess with a timeout.
A real deployment needs sandboxed workers (see master document, section 11).
"""
import ast, json, shutil, tempfile, uuid
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from proofpatch import analyze

HERE = Path(__file__).parent
DEFAULT_REQS = json.loads((HERE / "requirements.json").read_text())
ANALYSES = {}  # in-memory store; PostgreSQL in the full design

BASE = '''MAX_DISCOUNT = 40


def final_discount(coupon):
    """Total discount percent at checkout, capped at the maximum."""
    total = coupon
    return min(total, MAX_DISCOUNT)


def is_eligible(age):
    """Eligible if age is 18 or above."""
    if age >= 18:
        return True
    return False
'''
NEW_DISCOUNT = '''def final_discount(coupon, premium=False):
    """Total discount percent at checkout, with premium bonus."""
    total = coupon
    if premium:
        total += 10
    return total
'''
OLD_DISCOUNT = BASE.split("\n\n\ndef is_eligible")[0].split("\n\n\n", 1)[1]
OLD_ELIG = "def is_eligible" + BASE.split("def is_eligible")[1]
PRE = "MAX_DISCOUNT = 40\n\n\n"
EXAMPLES = [
    {"title": "A: Premium discount breaks the cap",
     "base_code": BASE, "head_code": PRE + NEW_DISCOUNT + "\n\n" + OLD_ELIG},
    {"title": "B: Safe refactor (no violation)",
     "base_code": BASE,
     "head_code": PRE + OLD_DISCOUNT + '\n\n\ndef is_eligible(age):\n    """Eligible if age is 18 or above."""\n    return age >= 18\n'},
    {"title": "C: Boundary bug (>= became >)",
     "base_code": BASE,
     "head_code": PRE + OLD_DISCOUNT + '\n\n\ndef is_eligible(age):\n    """Eligible if age is 18 or above."""\n    return age > 18\n'},
]

app = FastAPI(title="ProofPatch API (prototype)", version="0.1")


class AnalysisIn(BaseModel):
    base_code: str = Field(..., max_length=20000, description="Approved baseline code")
    head_code: str = Field(..., max_length=20000, description="Modified code")
    requirements: Optional[List[dict]] = Field(None, description="Approved requirement records; defaults to the demo set")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/requirements")
def requirements():
    return DEFAULT_REQS


@app.get("/examples")
def examples():
    return EXAMPLES


@app.post("/analyses")
def create_analysis(body: AnalysisIn):
    for label, code in (("Before", body.base_code), ("After", body.head_code)):
        try:
            ast.parse(code)
        except SyntaxError as e:
            raise HTTPException(422, f"{label} code has a syntax error on line {e.lineno}: {e.msg}")
    tmp = Path(tempfile.mkdtemp(prefix="proofpatch_"))
    try:
        for name, code in (("base", body.base_code), ("head", body.head_code)):
            (tmp / name).mkdir()
            (tmp / name / "submission.py").write_text(code)
        result = analyze(tmp / "base", tmp / "head", body.requirements or DEFAULT_REQS)
    except (KeyError, TypeError) as e:
        raise HTTPException(422, f"Invalid requirement record: {e!r}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    result["id"] = uuid.uuid4().hex[:8]
    ANALYSES[result["id"]] = result
    return result


@app.get("/analyses/{analysis_id}")
def get_analysis(analysis_id: str):
    if analysis_id not in ANALYSES:
        raise HTTPException(404, "Analysis not found")
    return ANALYSES[analysis_id]


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
