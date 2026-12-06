import json
from pathlib import Path

RESULTS = Path(__file__).parent / "results"


def latest_run(path: str | None = None) -> Path:
    if path:
        return Path(path)
    runs = sorted(RESULTS.glob("run-*.json"))
    if not runs:
        raise SystemExit("No saved run found. Run: python -m evals.run_pipeline")
    return runs[-1]


def load_run(path: str | None = None) -> tuple[Path, dict]:
    file = latest_run(path)
    run = json.loads(file.read_text())
    for case in run["cases"]:
        # The agent may search twice and get the same chunks twice; count each once.
        case["contexts"] = list(dict.fromkeys(case["contexts"]))
    return file, run
