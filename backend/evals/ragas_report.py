"""Score a saved run with RAGAS and print a report.

    python -m evals.ragas_report                 # newest run
    python -m evals.ragas_report path/to/run.json
"""
import os
import sys
import warnings

os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")
warnings.filterwarnings("ignore")

import pandas as pd
from ragas import EvaluationDataset, SingleTurnSample, evaluate
from ragas.embeddings import LangchainEmbeddingsWrapper
from ragas.llms import LangchainLLMWrapper
from ragas.metrics import (
    Faithfulness,
    LLMContextPrecisionWithReference,
    LLMContextRecall,
    ResponseRelevancy,
)
from ragas.run_config import RunConfig

from evals.common import load_run
from evals.judge import JUDGE_MODEL, PROVIDER, judge_chat_model, judge_embeddings

# Only questions answered from retrieved text can be scored on retrieval quality.
SCORED = {"documents", "exact-term", "paraphrase", "injection", "web"}
INPUT_COLUMNS = {"user_input", "response", "retrieved_contexts", "reference"}
RENAME = {"llm_context_precision_with_reference": "context_precision"}


def source_hit_rate(rows: list[dict]) -> float | None:
    """Free retrieval check: did the expected file show up among the sources?"""
    expected = [r for r in rows if r["expected_sources"]]
    if not expected:
        return None
    return sum(set(r["expected_sources"]) <= set(r["source_files"]) for r in expected) / len(expected)


def main(path: str | None = None) -> None:
    file, run = load_run(path)
    rows = [r for r in run["cases"] if r["category"] in SCORED and r["contexts"] and not r["error"]]
    skipped = len(run["cases"]) - len(rows)
    print(f"Run: {file.name} | {run['meta']} | judge: {PROVIDER}/{JUDGE_MODEL}")
    print(f"Scoring {len(rows)} questions ({skipped} skipped: no retrieved text, or not a retrieval question)\n")

    dataset = EvaluationDataset(
        samples=[
            SingleTurnSample(
                user_input=r["question"], response=r["answer"],
                retrieved_contexts=r["contexts"], reference=r["reference"],
            )
            for r in rows
        ]
    )
    llm = LangchainLLMWrapper(judge_chat_model())
    result = evaluate(
        dataset,
        metrics=[
            Faithfulness(),
            ResponseRelevancy(strictness=1),  # Groq allows one generation per call
            LLMContextPrecisionWithReference(),
            LLMContextRecall(),
        ],
        llm=llm,
        embeddings=LangchainEmbeddingsWrapper(judge_embeddings()),
        run_config=RunConfig(max_workers=1, timeout=600),
        show_progress=False,
    )

    scores = result.to_pandas()
    scores = scores[[c for c in scores.columns if c not in INPUT_COLUMNS]].rename(columns=RENAME)
    scores.insert(0, "category", [r["category"] for r in rows])
    scores.insert(0, "id", [r["id"] for r in rows])

    pd.set_option("display.width", 200, "display.max_columns", 20)
    print(scores.round(2).to_string(index=False))
    print("\nAverage by category:")
    print(scores.drop(columns="id").groupby("category").mean(numeric_only=True).round(2).to_string())
    print("\nOverall average:")
    print(scores.drop(columns=["id", "category"]).mean().round(2).to_string())
    hit = source_hit_rate(run["cases"])
    if hit is not None:
        print(f"\nSource hit rate (expected file among the sources): {hit:.0%}")

    out = file.with_name(file.stem + "-ragas.csv")
    scores.to_csv(out, index=False)
    print("Saved", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
