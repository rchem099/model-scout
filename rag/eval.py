"""For each method: % of questions whose expected document is in the top 3. One command: python -m rag.eval"""

import csv
from pathlib import Path

from rag.retrieve import METHODS, Retriever

ROOT = Path(__file__).resolve().parent.parent
K = 3


def main():
    retriever = Retriever()
    questions = list(csv.DictReader(open(ROOT / "rag" / "eval_questions.csv")))
    hits = {m: 0 for m in METHODS}
    dense_fails = []

    for q in questions:
        found = {}
        for m in METHODS:
            top_docs = [c["doc_id"] for c in retriever.search(m, q["question"], K)]
            found[m] = q["expected_doc_id"] in top_docs
            hits[m] += found[m]
        if not found["dense"] and found["bm25"]:
            dense_fails.append(q["question"])

    lines = [f"# Retrieval comparison (hit@{K}, {len(questions)} questions)", "",
             "| method | hits | hit@3 |", "|---|---|---|"]
    for m in METHODS:
        lines.append(f"| {m} | {hits[m]}/{len(questions)} | {hits[m] / len(questions):.0%} |")
    lines += ["", "## Questions where dense failed but BM25 succeeded", ""]
    lines += [f"- {q}" for q in dense_fails] or ["- none"]

    report = "\n".join(lines)
    print(report)
    (ROOT / "docs" / "part2-retrieval.md").write_text(report + "\n")


if __name__ == "__main__":
    main()
