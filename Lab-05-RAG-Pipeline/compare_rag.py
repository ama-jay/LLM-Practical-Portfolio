
import time
from pathlib import Path
from rag_pipeline import ask_university

# 1. Define experimental methods
methods = {
    "Method 1 - Reranking": {
        "use_query_expansion": False,
        "use_multi_hop": False,
        "use_compression": False
    },

    "Method 2 - Reranking + Query Expansion": {
        "use_query_expansion": True,
        "use_multi_hop": False,
        "use_compression": False
    },

    "Method 3 - Reranking + Query Expansion + Multi-Hop": {
        "use_query_expansion": True,
        "use_multi_hop": True,
        "use_compression": False
    },

    "Method 4 - All Four Techniques": {
        "use_query_expansion": True,
        "use_multi_hop": True,
        "use_compression": True
    }
}

# 2. Enter the same question for all methods
question = input("Enter your question: ")

results = []

# 3. Run each method
for method_name, settings in methods.items():

    print("\n" + "=" * 70)
    print(method_name)
    print("=" * 70)

    start = time.perf_counter()

    result = ask_university(question, **settings)

    elapsed = time.perf_counter() - start

    print("\nANSWER:")
    print(result["answer"])

    print("\nSOURCES:")

    for i, source in enumerate(result["sources"], start=1):
        print(
            f"[Source {i}] {source['document']} "
            f"- Page {source['page']}"
        )

    print(f"\nResponse Time: {elapsed:.2f} seconds")

    results.append({
        "method": method_name,
        "answer": result["answer"],
        "sources": result["sources"],
        "time": elapsed
    })

# 4. Create results folder
results_dir = Path(__file__).resolve().parent / "results"
results_dir.mkdir(exist_ok=True)

output_file = results_dir / "comparison_results.txt"

# 5. Save experimental results
with open(output_file, "w", encoding="utf-8") as file:

    file.write(f"Question: {question}\n")

    for result in results:

        file.write("\n" + "=" * 70 + "\n")
        file.write(result["method"] + "\n")
        file.write("=" * 70 + "\n")

        file.write("\nAnswer:\n")
        file.write(result["answer"] + "\n")

        file.write("\nSources:\n")

        for i, source in enumerate(result["sources"], start=1):
            file.write(
                f"[Source {i}] {source['document']} "
                f"- Page {source['page']}\n"
            )

        file.write(
            f"\nResponse Time: {result['time']:.2f} seconds\n"
        )

print("\nComparison completed.")
print(f"Results saved to: {output_file}")
