r"""Part C: reuse the EXISTING RAG from Lab Session 5 (three tools).

The previously indexed ChromaDB database from Lab 5 is used as-is.
This script NEVER re-ingests PDFs, NEVER creates a new Chroma collection,
and NEVER overwrites the original Lab 5 files.

Tools: Calculator, Memory Search (SQLite), RAG Search (Lab 5 ChromaDB).

PowerShell:
  cd "D:\Agents 14-11-2026"
  & "D:\Lab-05-RAG-Pipeline\rag_env\Scripts\Activate.ps1"
  python part_c_reuse_lab5.py

Optional when auto-discovery finds multiple DB folders or collections:
  $env:LAB5_CHROMA_DIR = 'D:\Lab-05-RAG-Pipeline\chroma_db'
  $env:LAB5_COLLECTION = 'your_actual_collection_name'

Use exactly the same embedding model as the Lab 5 ingestion process.
If your Lab 5 was in a different folder, update LAB5_PROJECT below.
"""

import operator
import os
import re
import sqlite3
import subprocess
import time
from decimal import Decimal
from pathlib import Path

import chromadb
import pyautogui
import pygetwindow as gw
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_chroma import Chroma
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langgraph.checkpoint.sqlite import SqliteSaver


# ---------------------------- Configuration ---------------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "agent_memory.sqlite"
LAB5_PROJECT = Path(r"D:\Lab-05-RAG-Pipeline")
LAB5_DB_OVERRIDE = os.environ.get("LAB5_CHROMA_DIR")
LAB5_COLLECTION_OVERRIDE = os.environ.get("LAB5_COLLECTION")

LLM_MODEL = "llama3.2:3b"
EMBEDDING_MODEL = "qwen3-embedding:0.6b"  # Same as your earlier RAG project

# Same thread ID as the Part B example, to continue its stored conversation.
THREAD_ID = "calculator_memory_lab"

# The original Lab 5 retrieval embeddings must use the same model used for ingestion.
# If your lab used a different model, update EMBEDDING_MODEL above before running.


def setup_database() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS user_facts (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   fact TEXT NOT NULL UNIQUE,
                   created_at TEXT DEFAULT CURRENT_TIMESTAMP
               )"""
        )


def save_user_fact(message: str) -> bool:
    """Capture a few clear personal facts automatically, without adding a 4th tool."""
    cleaned = message.strip().replace("’", "'").rstrip(".!?; ")

    name_match = re.fullmatch(
        r"(?i)(?:(?:hi|hey|hello)\b[\s,!.:-]*)?"
        r"(?:my\s+name\s+is|my\s+name's|i\s+am|i'm|im|call\s+me)"
        r"\s+(?P<name>[a-z][a-z' -]{0,60})",
        cleaned,
    )
    if name_match:
        name = " ".join(name_match.group("name").split())
        if name.lower() in {"studying", "working", "learning", "looking"}:
            return False
        fact = f"My name is {name}"
        with sqlite3.connect(DB_PATH) as conn:
            existing = conn.execute(
                "SELECT fact FROM user_facts WHERE lower(fact) LIKE 'my name is %'"
            ).fetchall()
            if len(existing) == 1 and existing[0][0] == fact:
                return False
            conn.execute("DELETE FROM user_facts WHERE lower(fact) LIKE 'my name is %'")
            conn.execute("INSERT INTO user_facts(fact) VALUES (?)", (fact,))
        return True

    patterns = (
        r"i live in\s+.+",
        r"i study\s+.+",
        r"my favou?rite\s+.+?\s+is\s+.+",
        r"remember\s+(?:that\s+)?.+",
    )
    if not any(re.fullmatch(p, cleaned, flags=re.IGNORECASE) for p in patterns):
        return False

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.execute(
            "INSERT OR IGNORE INTO user_facts (fact) VALUES (?)", (cleaned,)
        )
        return cursor.rowcount > 0


# ------------------------------ Tool 1 --------------------------------------
@tool
def calculator(expression: str) -> str:
    """Perform arithmetic in Windows Calculator.

    Supply exactly two nonnegative numbers and an operator +, -, *, or /,
    for example '25 * 4' or '5 + 6'. Do not supply a whole sentence.
    """
    print("[Tool] Calculator")
    expression = expression.replace("×", "*").replace("÷", "/")
    match = re.fullmatch(
        r"\s*(\d+(?:\.\d+)?)\s*([+*/-])\s*(\d+(?:\.\d+)?)\s*", expression
    )
    if not match:
        return "Use a single expression such as 25 * 4 or 5 + 6."

    left, symbol, right = match.groups()
    a, b = Decimal(left), Decimal(right)
    if symbol == "/" and b == 0:
        return "Cannot divide by zero."

    result = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv,
    }[symbol](a, b)

    try:
        subprocess.Popen(["calc.exe"])
        window = None
        for _ in range(20):
            windows = [
                w for w in gw.getWindowsWithTitle("Calculator")
                if w.title.strip() == "Calculator"
            ]
            if windows:
                window = windows[0]
                break
            time.sleep(0.5)
        if window is None:
            return f"Result: {result}. The Calculator window could not be found."

        if window.isMinimized:
            window.restore()
        window.activate()
        time.sleep(0.6)
        pyautogui.press("esc", presses=2, interval=0.15)
        pyautogui.write(left, interval=0.12)
        pyautogui.press({
            "+": "add", "-": "subtract", "*": "multiply", "/": "divide"
        }[symbol])
        time.sleep(0.2)
        pyautogui.write(right, interval=0.12)
        pyautogui.press("enter")
    except Exception as exc:
        return f"Calculated result: {result}. Calculator automation failed: {exc}"

    # Result is computed by Python; it is not scraped from Calculator's display.
    return f"Calculator entered {left} {symbol} {right}. Result: {result}"


# ------------------------------ Tool 2 --------------------------------------
@tool
def memory_search(query: str) -> str:
    """Search saved personal information from SQLite.

    Use this for the user's name, preferences, studies, residence, or
    'What do you remember about me?' Do not use it for university facts.
    """
    print("[Tool] Memory Search")
    with sqlite3.connect(DB_PATH) as conn:
        facts = [r[0] for r in conn.execute(
            "SELECT fact FROM user_facts ORDER BY id DESC LIMIT 200"
        )]
    if not facts:
        return "No saved personal information yet."

    query_lower = query.lower()
    if "name" in query_lower or "who am i" in query_lower:
        matches = [f for f in facts if f.lower().startswith("my name is ")]
    elif any(p in query_lower for p in ("remember", "know about me", "saved")):
        matches = facts[:15]
    else:
        stopwords = {"what", "which", "who", "where", "when", "is", "are", "the",
                     "my", "me", "i", "do", "you", "about", "tell", "please", "can"}
        terms = [w for w in re.findall(r"[a-z0-9]+", query_lower) if w not in stopwords]
        matches = [f for f in facts if any(t in f.lower() for t in terms)][:15]

    if not matches:
        return "No matching information in the user's saved memory."
    return "Saved user information:\n" + "\n".join(f"- {fact}" for fact in matches)


# ------------------------- RAG knowledge base -------------------------------
def find_existing_chroma_db() -> Path:
    """Find an existing Lab 5 ChromaDB index; do not create a new one."""
    if LAB5_DB_OVERRIDE:
        path = Path(LAB5_DB_OVERRIDE)
        if not (path / "chroma.sqlite3").is_file():
            raise FileNotFoundError(
                f"No chroma.sqlite3 in LAB5_CHROMA_DIR: {path}. "
                "Set it to the directory containing chroma.sqlite3."
            )
        return path

    if not LAB5_PROJECT.is_dir():
        raise FileNotFoundError(
            f"Lab 5 project folder not found: {LAB5_PROJECT}. "
            "Change LAB5_PROJECT at the top of this file."
        )

    matches = []
    for root, subdirs, filenames in os.walk(LAB5_PROJECT):
        # Skip large irrelevant folders, especially the existing Python environment.
        subdirs[:] = [d for d in subdirs if d.lower() not in {
            "rag_env", ".venv", "venv", ".git", "node_modules", "__pycache__"
        }]
        if "chroma.sqlite3" in filenames:
            matches.append(Path(root))

    if not matches:
        raise FileNotFoundError(
            f"No persisted Chroma index (chroma.sqlite3) found in {LAB5_PROJECT}. "
            "Verify Lab 5 ingest.py was run and check its persist_directory."
        )
    if len(matches) != 1:
        paths = "\n".join(str(p) for p in matches)
        raise RuntimeError(
            "Found multiple Lab 5 Chroma databases. Set LAB5_CHROMA_DIR in "
            f"PowerShell to the one used by rag_pipeline.py:\n{paths}"
        )
    return matches[0]


def create_knowledge_base() -> Chroma:
    """Connect to Lab 5's existing Chroma index using the same embeddings."""
    db_dir = find_existing_chroma_db()
    client = chromadb.PersistentClient(path=str(db_dir))
    collections = [(c.name, c.count()) for c in client.list_collections()]
    indexed = [(name, count) for name, count in collections if count > 0]

    if not indexed:
        raise RuntimeError(
            f"No populated Chroma collection in {db_dir}. "
            "Check Lab 5 ingest.py and the directory it uses."
        )

    if LAB5_COLLECTION_OVERRIDE:
        match = [x for x in indexed if x[0] == LAB5_COLLECTION_OVERRIDE]
        if not match:
            raise RuntimeError(
                f"Collection {LAB5_COLLECTION_OVERRIDE!r} not found or empty. "
                f"Available collections: {indexed}"
            )
        collection_name, n_chunks = match[0]
    elif len(indexed) == 1:
        collection_name, n_chunks = indexed[0]
    else:
        raise RuntimeError(
            f"More than one populated collection in {db_dir}: {indexed}. "
            "Set LAB5_COLLECTION to the one used in Lab 5 rag_pipeline.py."
        )

    embeddings = OllamaEmbeddings(model=EMBEDDING_MODEL)
    # Use get_collection to validate the collection already exists.
    # LangChain Chroma only connects to it; we NEVER add documents.
    print(f"[RAG] Reusing Lab 5 database: {db_dir}")
    print(f"[RAG] Collection: {collection_name} | indexed chunks: {n_chunks}")
    return Chroma(
        client=client,
        collection_name=collection_name,
        embedding_function=embeddings,
    )


# ------------------------------ Tool 3 --------------------------------------
# Assign after initialization, but no extra agent tool is created.
vectorstore: Chroma | None = None


@tool
def search_university_knowledge(query: str) -> str:
    """Search the university PDF knowledge base using RAG.

    Use for academic-program questions, course subjects, regulations,
    timetables, university policies, handbook details, and other questions
    that must be answered from provided university documents.
    Give the user's natural-language question as the query.
    """
    print(f"[Tool] RAG Search: {query}")
    if vectorstore is None or vectorstore._collection.count() == 0:
        return "Lab 5 knowledge base is unavailable. Check the existing ChromaDB index."

    try:
        documents = vectorstore.similarity_search(query, k=4)
    except Exception as exc:
        return f"RAG retrieval failed: {exc}"

    if not documents:
        return "No relevant excerpts found in the Lab 5 university knowledge base."

    excerpts = []
    for i, doc in enumerate(documents, start=1):
        source = doc.metadata.get("source", "Unknown PDF")
        page = doc.metadata.get("page", "unknown")
        snippet = doc.page_content.strip()[:1150]
        excerpts.append(f"Result {i} | Source: {source} | PDF page: {page}\n{snippet}")
        print(f"[RAG Source] {source}, PDF page {page}")
    return "\n\n".join(excerpts)


def main() -> None:
    global vectorstore
    setup_database()
    try:
        vectorstore = create_knowledge_base()
    except Exception as exc:
        print(f"[RAG] Failed to initialize: {exc}")
        print("Check Lab 5 ChromaDB folder/collection and the matching embedding model.")
        return

    llm = ChatOllama(model=LLM_MODEL, temperature=0)

    with SqliteSaver.from_conn_string(str(DB_PATH)) as checkpointer:
        agent = create_agent(
            model=llm,
            tools=[calculator, memory_search, search_university_knowledge],
            checkpointer=checkpointer,
            system_prompt=(
                "You are a student AI assistant with exactly three tools: Calculator, "
                "Memory Search, and RAG Search. "
                "Use Calculator for math. "
                "For any question about previously saved personal information, ALWAYS "
                "call memory_search; answer from that result only. "
                "For questions about university subjects, degree programs, academic rules, "
                "or handbook contents, ALWAYS call search_university_knowledge. "
                "Answer ONLY using retrieved PDF excerpts, and cite each source name "
                "and PDF page number that supports the answer. "
                "If the PDF does not contain an answer, say you could not verify it "
                "instead of guessing. "
                "Use short-term conversation context to understand follow-ups."
            ),
        )
        config = {"configurable": {"thread_id": THREAD_ID}}
        print("=" * 57)
        print("PART C - RAG POWERED AI AGENT")
        print("TOOLS: Calculator | Memory Search | RAG Search")
        print("SHORT-TERM: SQLite conversation checkpoints")
        print("LONG-TERM: SQLite saved user facts")
        print(f"MEMORY DB: {DB_PATH}")
        print(f"LAB 5 RAG PROJECT: {LAB5_PROJECT}")
        print("Type 'exit' to quit")
        print("=" * 57)

        while True:
            try:
                question = input("\nYou: ").strip()
            except (KeyboardInterrupt, EOFError):
                print("\nGoodbye. SQLite memory has been preserved.")
                break
            if question.lower() in {"exit", "quit"}:
                print("Goodbye. SQLite memory has been preserved.")
                break
            if not question:
                continue

            if save_user_fact(question):
                print("[Memory] Saved a personal fact to SQLite")

            try:
                result = agent.invoke(
                    {"messages": [{"role": "user", "content": question}]},
                    config={**config, "recursion_limit": 12},
                )
                print("\nAgent:", result["messages"][-1].content)
            except Exception as exc:
                print("\nAgent error:", exc)
                print("Check that Ollama is running and both models are installed.")


if __name__ == "__main__":
    main()
