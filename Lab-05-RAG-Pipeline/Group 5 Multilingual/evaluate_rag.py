
# =====================================================
# GROUP 5 - MULTILINGUAL RAG RETRIEVAL EVALUATION
# English / Sinhala / Tamil
# =====================================================

import csv
import time
from pathlib import Path
from statistics import mean

from multilingual_rag import retrieve_multilingual

BASE_DIR = Path(__file__).resolve().parent

DATASET = (
    BASE_DIR / "evaluation" /
    "peradeniya_multilingual_rag_eval_60.csv"
)

RESULTS_DIR = BASE_DIR / "evaluation"
RESULTS_DIR.mkdir(exist_ok=True)

RESULTS_FILE = RESULTS_DIR / "results.csv"
SUMMARY_FILE = RESULTS_DIR / "summary.csv"

LANGUAGE_MAP = {
    "en": "English",
    "si": "Sinhala",
    "ta": "Tamil"
}

METHODS = ["direct", "translation", "combined"]


# -----------------------------------------------------
# 1. LOAD EVALUATION DATASET
# -----------------------------------------------------

def load_questions():

    with open(
        DATASET,
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    if not rows:
        raise ValueError("Evaluation CSV is empty.")

    return rows


# -----------------------------------------------------
# 2. VERIFY SUPPORTING PDF PAGE
# -----------------------------------------------------

def is_relevant(doc, expected_document, pdf_page):
    """
    Compare a retrieved chunk against the
    ground-truth supporting PDF page.

    PyMuPDF page metadata starts at 0.
    CSV pdf_page starts at 1.
    """

    metadata = doc.metadata

    actual_document = metadata.get("filename", "")

    actual_page = metadata.get("page")

    if actual_page is None:
        return False

    return (
        actual_document == expected_document
        and int(actual_page) + 1 == int(pdf_page)
    )


# -----------------------------------------------------
# 3. CALCULATE RETRIEVAL METRICS
# -----------------------------------------------------

def calculate_metrics(docs, expected_document, pdf_page):

    relevant_positions = []

    for rank, doc in enumerate(docs[:5], start=1):

        if is_relevant(
            doc,
            expected_document,
            pdf_page
        ):
            relevant_positions.append(rank)

    # Page-hit proxy for Recall@5
    recall_at_5 = (
        1.0 if relevant_positions else 0.0
    )

    # Reciprocal rank of first page match
    mrr = (
        1.0 / relevant_positions[0]
        if relevant_positions else 0.0
    )

    return recall_at_5, mrr


# -----------------------------------------------------
# 4. RUN ALL EXPERIMENTS
# -----------------------------------------------------

def evaluate():

    questions = load_questions()

    print("Total questions:", len(questions))
    print("Methods:", METHODS)

    all_results = []

    for index, row in enumerate(questions, start=1):

        question_id = row["question_id"]
        question = row["question"]

        language = LANGUAGE_MAP[
            row["language"].strip().lower()
        ]

        expected_document = row["supporting_document"]
        pdf_page = int(row["pdf_page"])

        for method in METHODS:

            print(
                f"[{index}/{len(questions)}] "
                f"{question_id} | {method}"
            )

            start = time.perf_counter()

            try:
                docs, translated = retrieve_multilingual(
                    question=question,
                    language=language,
                    method=method,
                    k=5
                )

                latency = time.perf_counter() - start

                recall, mrr = calculate_metrics(
                    docs,
                    expected_document,
                    pdf_page
                )

                retrieved_pages = ";".join(
                    str(int(doc.metadata.get("page", -1)) + 1)
                    for doc in docs
                )

                result = {
                    "question_id": question_id,
                    "concept_id": row["concept_id"],
                    "language": row["language"],
                    "method": method,
                    "recall_at_5": recall,
                    "mrr": mrr,
                    "latency_seconds": round(latency, 3),
                    "expected_pdf_page": pdf_page,
                    "retrieved_pdf_pages": retrieved_pages,
                    "translated_query": translated or "",
                    "error": ""
                }

            except Exception as e:

                result = {
                    "question_id": question_id,
                    "concept_id": row["concept_id"],
                    "language": row["language"],
                    "method": method,
                    "recall_at_5": "",
                    "mrr": "",
                    "latency_seconds": "",
                    "expected_pdf_page": pdf_page,
                    "retrieved_pdf_pages": "",
                    "translated_query": "",
                    "error": str(e)
                }

                print("ERROR:", e)

            all_results.append(result)

    # Save all individual test results
    with open(
        RESULTS_FILE,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(all_results[0].keys())
        )

        writer.writeheader()
        writer.writerows(all_results)

    print("\nSaved:", RESULTS_FILE)

    return all_results


# -----------------------------------------------------
# 5. GENERATE SUMMARY TABLE
# -----------------------------------------------------

def summarize(results):

    summaries = []

    for language in ["en", "si", "ta"]:

        for method in METHODS:

            selected = [
                r for r in results
                if r["language"] == language
                and r["method"] == method
                and not r["error"]
            ]

            failed = [
                r for r in results
                if r["language"] == language
                and r["method"] == method
                and r["error"]
            ]

            if not selected:
                continue

            summary = {
                "language": language,
                "method": method,
                "successful_tests": len(selected),
                "failed_tests": len(failed),
                "mean_recall_at_5": round(
                    mean(r["recall_at_5"] for r in selected),
                    4
                ),
                "mean_mrr": round(
                    mean(r["mrr"] for r in selected),
                    4
                ),
                "mean_latency_seconds": round(
                    mean(r["latency_seconds"] for r in selected),
                    3
                )
            }

            summaries.append(summary)

    if not summaries:
        print("No successful evaluations.")
        return

    with open(
        SUMMARY_FILE,
        "w",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=list(summaries[0].keys())
        )

        writer.writeheader()
        writer.writerows(summaries)

    print("\nEVALUATION SUMMARY")
    print("-" * 60)

    for row in summaries:
        print(
            f"{row['language']:3s} "
            f"{row['method']:12s} "
            f"Recall@5={row['mean_recall_at_5']:.3f} "
            f"MRR={row['mean_mrr']:.3f} "
            f"Latency={row['mean_latency_seconds']:.2f}s "
            f"Failures={row['failed_tests']}"
        )

    print("\nSaved:", SUMMARY_FILE)


# -----------------------------------------------------
# 6. START EVALUATION
# -----------------------------------------------------

if __name__ == "__main__":
    results = evaluate()
    summarize(results)
