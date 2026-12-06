# Evaluations (RAGAS and DeepEval)

These measure answer quality with an LLM judge. They are separate from `tests/`, which are fast unit tests that need no network.

```
corpus/          8 small fictional documents (no private data)
dataset.jsonl    17 questions with the expected answer, tools and source file
run_pipeline.py  runs the real app on every question and saves the result
ragas_report.py  scores a saved run with RAGAS
test_deepeval.py pytest tests with pass/fail thresholds (DeepEval)
judge.py         the judge model (default: Groq qwen/qwen3.8-27b)
```

## One-time setup (separate environment; it needs a newer `openai` than the app pins)
```bash
cd backend
python3 -m venv evals/.venv
evals/.venv/bin/pip install -r evals/requirements-eval.txt
```

## Run
```bash
cd backend
evals/.venv/bin/python -m evals.run_pipeline                 # ~10 min, uses Groq and Atlas
evals/.venv/bin/python -m evals.ragas_report                 # scores the newest run
evals/.venv/bin/python -m pytest evals/test_deepeval.py -v   # pass/fail per question
```
`python -m evals.run_pipeline --mode classic` runs the fixed pipeline instead, to compare.
Because the run is saved to `evals/results/`, scoring can be repeated without running the app again.

## What each part measures
| Check | Tool | Meaning |
|---|---|---|
| Faithfulness | RAGAS, DeepEval | Are the answer's claims supported by the retrieved text? |
| Answer relevancy | RAGAS, DeepEval | Does the answer address the question? |
| Context precision | RAGAS, DeepEval | Are useful chunks ranked near the top? |
| Context recall | RAGAS, DeepEval | Did retrieval find what the reference answer needs? |
| Correctness, rules | DeepEval `GEval` | Plain-English criteria (web is labelled, planted instructions are ignored, no invented facts) |
| Tool correctness | DeepEval | Did the agent call the expected tools? |
| Source hit rate | this repo | Was the expected file among the cited sources? (no LLM needed) |

## Notes
- The default judge is free (Groq) but limited to 8,000 tokens a minute, so a full scoring takes 15-30 minutes.
  For fast scoring add OpenRouter credit and use `EVAL_JUDGE_PROVIDER=openrouter` (a few US cents per run).
- RAGAS answer relevancy also calls the OpenRouter embedding model (a tiny cost).
- The corpus is uploaded under a throwaway user and deleted afterwards.
- Scores come from an LLM judge, so differences of a few points are noise.
- Change the judge with `EVAL_JUDGE_MODEL=...`.
- Telemetry is switched off for DeepEval.
