
from rag_pipeline import ask_university

print("University RAG Assistant")
print("------------------------")

while True:
    question = input("\nAsk a question (or type exit): ")

    if question.lower() == "exit":
        break

    result = ask_university(question)

    print("\nANSWER:")
    print(result["answer"])

    print("\nSOURCES:")
    for source in result["sources"]:
        print(
            f"{source['document']} - "
            f"Page {source['page']}"
        )
