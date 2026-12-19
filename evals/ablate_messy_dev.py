"""Item 1: Ablate messy-document retrieval knobs separately on the 300-page messy dev corpus."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_config(name: str, env_overrides: dict) -> dict:
    env = dict(os.environ)
    env["BRENDA_EMBED_BACKEND"] = "nomic"
    env["BRENDA_RERANK_BACKEND"] = "bge"
    env.update(env_overrides)
    p = subprocess.run(
        [sys.executable, str(ROOT / "evals" / "bench_messy_300p.py")],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads((ROOT / "evals" / "results_20261216_rag" / "messy_300p_corpus.json").read_text())
    return {
        "config": name,
        "overall_recall_at_5": data["overall_recall_at_5"],
        "parseable_recall_at_5": data["parseable_recall_at_5"],
        "reindex_ms": data["reindex_ms"],
        "median_search_ms": data["median_search_ms"],
        "by_format": data["by_format"],
    }


def main() -> None:
    configs = [
        ("0_baseline", {"BRENDA_CANDIDATE_K": "15", "BRENDA_CANDIDATE_MULT": "3", "BRENDA_RERANK_MAX_LEN": "512", "BRENDA_CHILD_TOKENS": "384", "BRENDA_CTX_HEADERS": "1", "BRENDA_WIDE_CSV_COLS": "999"}),
        ("1_candidate_k_40", {"BRENDA_CANDIDATE_K": "40", "BRENDA_CANDIDATE_MULT": "8", "BRENDA_RERANK_MAX_LEN": "512", "BRENDA_CHILD_TOKENS": "384", "BRENDA_CTX_HEADERS": "1", "BRENDA_WIDE_CSV_COLS": "999"}),
        ("2_rerank_maxlen_768", {"BRENDA_CANDIDATE_K": "15", "BRENDA_CANDIDATE_MULT": "3", "BRENDA_RERANK_MAX_LEN": "768", "BRENDA_CHILD_TOKENS": "384", "BRENDA_CTX_HEADERS": "1", "BRENDA_WIDE_CSV_COLS": "999"}),
        ("3_child_tokens_200", {"BRENDA_CANDIDATE_K": "15", "BRENDA_CANDIDATE_MULT": "3", "BRENDA_RERANK_MAX_LEN": "512", "BRENDA_CHILD_TOKENS": "200", "BRENDA_CHILD_OVERLAP": "40", "BRENDA_CTX_HEADERS": "1", "BRENDA_WIDE_CSV_COLS": "999"}),
        ("4_no_ctx_headers", {"BRENDA_CANDIDATE_K": "15", "BRENDA_CANDIDATE_MULT": "3", "BRENDA_RERANK_MAX_LEN": "512", "BRENDA_CHILD_TOKENS": "384", "BRENDA_CTX_HEADERS": "0", "BRENDA_WIDE_CSV_COLS": "999"}),
        ("5_wide_csv_batch_4", {"BRENDA_CANDIDATE_K": "15", "BRENDA_CANDIDATE_MULT": "3", "BRENDA_RERANK_MAX_LEN": "512", "BRENDA_CHILD_TOKENS": "384", "BRENDA_CTX_HEADERS": "1", "BRENDA_WIDE_CSV_COLS": "8"}),
        ("6_combined_best", {"BRENDA_CANDIDATE_K": "40", "BRENDA_CANDIDATE_MULT": "8", "BRENDA_RERANK_MAX_LEN": "768", "BRENDA_CHILD_TOKENS": "200", "BRENDA_CHILD_OVERLAP": "40", "BRENDA_CTX_HEADERS": "1", "BRENDA_WIDE_CSV_COLS": "8"}),
    ]
    rows = []
    for name, ov in configs:
        r = run_config(name, ov)
        rows.append(r)
        print(json.dumps(r), flush=True)
    out = ROOT / "evals" / "results_20261216_rag" / "messy_dev_ablation.json"
    out.write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
