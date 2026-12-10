"""ProofPatch prototype: requirement-aware regression check (base vs head).

Usage: python proofpatch.py sample/base sample/head requirements.json
Pipeline: changed functions (AST) -> requirement tracing -> oracle cases
          -> differential execution -> verdict -> report.json
"""
import ast, json, operator, re, subprocess, sys
from pathlib import Path

OPS = {"<=": operator.le, ">=": operator.ge, "==": operator.eq,
       "<": operator.lt, ">": operator.gt}
STOP = {"the", "and", "for", "are", "can", "not", "any", "than", "more",
        "users", "user", "with", "subject", "that", "this"}
THRESHOLD = 0.3

# Runs one scenario in a fresh process inside the given workspace.
RUNNER = """
import json, sys, importlib
sys.path.insert(0, ".")
f = getattr(importlib.import_module(sys.argv[1]), sys.argv[2])
try:
    print(json.dumps({"ok": f(**json.loads(sys.argv[3]))}))
except TypeError as e:
    print(json.dumps({"unsupported": str(e)}))
except Exception as e:
    print(json.dumps({"error": repr(e)}))
"""


def words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 2 and w not in STOP}


def functions(path):
    tree = ast.parse(Path(path).read_text())
    return {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


def changed_functions(base, head):
    """Functions that are new or whose AST differs between base and head."""
    out = []
    for hp in sorted(Path(head).rglob("*.py")):
        rel = hp.relative_to(head)
        bp = Path(base) / rel
        old = functions(bp) if bp.exists() else {}
        for name, node in functions(hp).items():
            if name not in old or ast.dump(old[name]) != ast.dump(node):
                module = rel.with_suffix("").as_posix().replace("/", ".")
                out.append({"module": module, "name": name, "node": node})
    return out


def trace_score(req, fn):
    """Keyword overlap between requirement text and function name/docstring/identifiers."""
    node = fn["node"]
    ids = " ".join(n.id for n in ast.walk(node) if isinstance(n, ast.Name))
    fw = words(fn["name"].replace("_", " ") + " " + (ast.get_docstring(node) or "") + " " + ids)
    rw = words(req["text"])
    return len(fw & rw) / len(rw) if rw else 0.0


def run(ws, module, func, args):
    try:
        p = subprocess.run([sys.executable, "-c", RUNNER, module, func, json.dumps(args)],
                           cwd=ws, capture_output=True, text=True, timeout=10)
        return json.loads(p.stdout.strip().splitlines()[-1])
    except Exception as e:  # import error, timeout, empty output
        return {"error": repr(e)}


def verdict(case, b, h):
    ok = lambda r: OPS[case["op"]](r["ok"], case["value"])
    if "ok" not in h:
        return "INCONCLUSIVE", f"head did not run cleanly: {h}"
    if ok(h):
        return "NO VIOLATION DETECTED", "oracle satisfied on head (tested scope only)"
    if "unsupported" in b:
        return "VERIFIED VIOLATION", "new behaviour: head checked directly against approved oracle"
    if "ok" in b and ok(b):
        return "VERIFIED VIOLATION", "base satisfies oracle, head breaks it"
    return "INCONCLUSIVE", "base also fails or errored: old defect, wrong oracle or environment"


def analyze(base, head, reqs):
    """Core pipeline on two directories. Returns a JSON-serialisable result dict."""
    reqs = [r for r in reqs if r.get("status") == "approved"]
    changed = changed_functions(base, head)
    findings, linked = [], set()
    for req in reqs:
        for fn in changed:
            score = trace_score(req, fn)
            if score < THRESHOLD:
                continue
            linked.add(req["id"])
            results = []
            for case in (c for c in req.get("oracle", []) if c["function"] == fn["name"]):
                b = run(base, fn["module"], fn["name"], case["args"])
                h = run(head, fn["module"], fn["name"], case["args"])
                v, why = verdict(case, b, h)
                results.append({"case": case, "base": b, "head": h, "verdict": v, "why": why})
            verdicts = {r["verdict"] for r in results}
            if not results:
                overall = "INCONCLUSIVE"  # linked, but no executable oracle case
            elif "VERIFIED VIOLATION" in verdicts:
                overall = "VERIFIED VIOLATION"
            elif "INCONCLUSIVE" in verdicts:
                overall = "INCONCLUSIVE"
            else:
                overall = "NO VIOLATION DETECTED"
            findings.append({"requirement": req["id"], "version": req.get("version", 1),
                             "text": req["text"], "function": fn["name"],
                             "trace_score": round(score, 2), "verdict": overall, "cases": results})
    return {"changed_functions": [f["name"] for f in changed], "findings": findings,
            "not_impacted": [r["id"] for r in reqs if r["id"] not in linked]}


def main(base, head, req_file):
    out = analyze(base, head, json.loads(Path(req_file).read_text()))
    print("Changed functions:", ", ".join(out["changed_functions"]) or "none")
    for f in out["findings"]:
        print(f"\n{f['requirement']} <- {f['function']}  (trace score {f['trace_score']:.2f})  {f['text']}")
        for r in f["cases"]:
            c = r["case"]
            print(f"  {f['function']}({c['args']}) expect {c['op']} {c['value']}")
            print(f"    base={r['base']}  head={r['head']}\n    -> {r['verdict']}: {r['why']}")
    print("\n=== SUMMARY ===")
    for f in out["findings"]:
        print(f"{f['requirement']} (v{f['version']}) via {f['function']}: {f['verdict']}")
    if out["not_impacted"]:
        print("Not impacted by this change:", ", ".join(out["not_impacted"]))
    Path("report.json").write_text(json.dumps(out, indent=2))
    print("\nFull evidence written to report.json")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("usage: python proofpatch.py <base_dir> <head_dir> <requirements.json>")
    main(*sys.argv[1:])
