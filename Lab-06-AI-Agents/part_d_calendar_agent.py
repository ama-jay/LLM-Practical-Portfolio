r"""Part D: Calculator + SQLite Memory + Lab 5 RAG + Google Calendar (five tools).

The previously indexed ChromaDB database from Lab 5 is used as-is.
This script NEVER re-ingests PDFs, NEVER creates a new Chroma collection,
and NEVER overwrites the original Lab 5 files.

Tools: Calculator, Memory Search, RAG Search (Lab 5 ChromaDB),
       Check Today's Google Calendar, Create Google Calendar Event.

OAuth setup: Enable Google Calendar API, create a Desktop app OAuth client,
download credentials.json beside this file, and add your Google email to
Google Auth Platform > Audience > Test users if in testing mode.

No Google login is needed until you use one of the Calendar tools.
Before creating an event, the program will ask for terminal confirmation.

Install extra libraries in the same rag_env:
  python -m pip install google-api-python-client google-auth-httplib2 google-auth-oauthlib tzdata

PowerShell:
  cd "D:\Agents 14-11-2026"
  & "D:\Lab-05-RAG-Pipeline\rag_env\Scripts\Activate.ps1"
  python part_d_calendar_agent.py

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
from datetime import datetime, timedelta, time as dt_time
from zoneinfo import ZoneInfo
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
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# ---------------------------- Configuration ---------------------------------
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "agent_memory.sqlite"
GOOGLE_CREDENTIALS_PATH = BASE_DIR / "credentials.json"  # Google OAuth desktop JSON
GOOGLE_TOKEN_PATH = BASE_DIR / "google_calendar_token.json"  # created after consent
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
CALENDAR_ID = "primary"
TIMEZONE_NAME = "Asia/Colombo"  # change to e.g. Australia/Melbourne if needed
CALENDAR_TZ = ZoneInfo(TIMEZONE_NAME)
_calendar_service = None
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


# ------------------------- Google Calendar OAuth ----------------------------
def get_calendar_service():
    """Authenticate the desktop app using browser consent (cached per run)."""
    global _calendar_service
    if _calendar_service is not None:
        return _calendar_service

    if not GOOGLE_CREDENTIALS_PATH.is_file():
        raise FileNotFoundError(
            f"Missing {GOOGLE_CREDENTIALS_PATH}. Download Desktop OAuth client "
            "JSON from Google Cloud and rename it credentials.json."
        )

    creds = None
    if GOOGLE_TOKEN_PATH.is_file():
        creds = Credentials.from_authorized_user_file(
            str(GOOGLE_TOKEN_PATH), GOOGLE_SCOPES
        )

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(GOOGLE_CREDENTIALS_PATH), GOOGLE_SCOPES
            )
            print("[Google] Opening the browser for Google Calendar consent...")
            creds = flow.run_local_server(port=0)

        GOOGLE_TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")

    _calendar_service = build("calendar", "v3", credentials=creds,
                              cache_discovery=False)
    return _calendar_service


def parse_calendar_time(value: str) -> datetime:
    """Convert ISO date/time (local or offset-aware) into configured time zone."""
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(
            f"Use ISO format YYYY-MM-DDTHH:MM, e.g. 2026-11-16T14:00. Got {value!r}."
        ) from exc
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=CALENDAR_TZ)
    return parsed.astimezone(CALENDAR_TZ)


# ------------------------------ Tool 4 --------------------------------------
@tool
def check_todays_schedule() -> str:
    """Read today's events on the user's Google primary calendar.
    Call this when asked 'What's on my calendar today?' or today's schedule.
    Returns actual Google Calendar data, not predictions.
    """
    print("[Tool] Google Calendar — Check Today's Schedule")
    try:
        now = datetime.now(CALENDAR_TZ)
        today_start = datetime.combine(now.date(), dt_time.min, tzinfo=CALENDAR_TZ)
        tomorrow_start = today_start + timedelta(days=1)
        service = get_calendar_service()
        items = []
        page_token = None
        while True:
            page = service.events().list(
                calendarId=CALENDAR_ID,
                timeMin=today_start.isoformat(),
                timeMax=tomorrow_start.isoformat(),
                timeZone=TIMEZONE_NAME,
                singleEvents=True,
                orderBy="startTime",
                maxResults=250,
                pageToken=page_token,
            ).execute()
            items.extend(page.get("items", []))
            page_token = page.get("nextPageToken")
            if not page_token:
                break

        if not items:
            return f"No events on {now.date().isoformat()} ({TIMEZONE_NAME})."

        output = [f"Calendar schedule for {now.date().isoformat()} ({TIMEZONE_NAME}):"]
        for event in items:
            start = event.get("start", {})
            end = event.get("end", {})
            summary = event.get("summary", "(Untitled event)")
            if "dateTime" in start:
                a = parse_calendar_time(start["dateTime"]).strftime("%H:%M")
                b = (parse_calendar_time(end["dateTime"]).strftime("%H:%M")
                     if "dateTime" in end else "?")
                time_label = f"{a}–{b}"
            else:
                time_label = "All day"
            output.append(f"- {time_label}: {summary}")
        return "\n".join(output)
    except Exception as exc:
        print(f"[ACTUAL ERROR] {exc}")
        return f"Google Calendar schedule lookup failed: {exc}"

# ------------------------------ Tool 5 --------------------------------------
@tool
def create_calendar_event(
    title: str,
    start_iso: str,
    end_iso: str,
    description: str = "",
) -> str:
    """Create a calendar event with terminal approval.

    Provide the event title and BOTH start_iso and end_iso using
    YYYY-MM-DDTHH:MM local time (24-hour clock), e.g. 2026-11-16T14:00.
    Ask the user for missing date/end time before calling this tool.
    Use only when the user specifically asks to create/add/book an event.
    """
    print("[Tool] Google Calendar — Create Event")
    try:
        start_dt = parse_calendar_time(start_iso)
        end_dt = parse_calendar_time(end_iso)
    except ValueError as exc:
        return str(exc)
    if not title.strip():
        return "Event title cannot be blank."
    if end_dt <= start_dt:
        return "End time must be after start time."
    if end_dt - start_dt > timedelta(days=7):
        return "Event is unusually long; please choose a shorter duration."

    print("\n[CONFIRM GOOGLE CALENDAR EVENT]")
    print("Title:", title)
    print("Start:", start_dt.strftime("%Y-%m-%d %H:%M %Z"), TIMEZONE_NAME)
    print("End:  ", end_dt.strftime("%Y-%m-%d %H:%M %Z"), TIMEZONE_NAME)
    if description:
        print("Description:", description)
    print("Calendar: primary")
    approved = input("Create this event in Google Calendar? (yes/no): ").strip().lower()
    if approved not in {"y", "yes"}:
        return "Event creation cancelled. Nothing was added to Google Calendar."

    try:
        service = get_calendar_service()
        body = {
            "summary": title.strip(),
            "description": description,
            "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE_NAME},
            "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE_NAME},
        }
        created = service.events().insert(
            calendarId=CALENDAR_ID,
            body=body,
        ).execute()
        return (f"Created Google Calendar event: {created.get('summary', title)} "
                f"({start_dt:%Y-%m-%d %H:%M} to {end_dt:%H:%M} "
                f"{TIMEZONE_NAME}). Link: {created.get('htmlLink', 'not provided')}")
    except Exception as exc:
        print(f"[ACTUAL ERROR] {exc}")
        return f"Google Calendar event creation failed: {exc}"


def main() -> None:
    global vectorstore
    setup_database()
    try:
        vectorstore = create_knowledge_base()
    except Exception as exc:
        print(f"[RAG] Failed to initialize: {exc}")
        print("[RAG] Calendar and memory tools will still work, but RAG Search is unavailable.")

    llm = ChatOllama(model=LLM_MODEL, temperature=0)

    with SqliteSaver.from_conn_string(str(DB_PATH)) as checkpointer:
        agent = create_agent(
            model=llm,
            tools=[calculator, memory_search, search_university_knowledge,
                   check_todays_schedule, create_calendar_event],
            checkpointer=checkpointer,
            system_prompt=(
                "You are a student AI assistant with five tools: Calculator, "
                "Memory Search, RAG Search, Google Calendar Schedule, and Google Calendar Creation. "
                "Use Calculator for math. "
                "For any question about previously saved personal information, ALWAYS "
                "call memory_search; answer from that result only. "
                "For questions about university subjects, degree programs, academic rules, "
                "or handbook contents, ALWAYS call search_university_knowledge. "
                "Answer ONLY using retrieved PDF excerpts, and cite each source name "
                "and PDF page number that supports the answer. "
                "If the PDF does not contain an answer, say you could not verify it "
                "instead of guessing. "
                "Use check_todays_schedule for the user's schedule today. "
                "Use create_calendar_event ONLY after the user asks to create an event. "
                "Never invent a missing end time, date, or event title: ask for clarification. "
                "When giving times for calendar tool inputs, use ISO YYYY-MM-DDTHH:MM "
                "in timezone " + TIMEZONE_NAME + ". "
                "Today's local date is " + datetime.now(CALENDAR_TZ).date().isoformat() + ". "
                "The create tool requests explicit terminal confirmation. "
                "Do not claim an event was created unless the tool confirms it. "
                "Use short-term conversation context to understand follow-ups."
            ),
        )
        config = {"configurable": {"thread_id": THREAD_ID}}
        print("=" * 57)
        print("PART D - AI AGENT WITH GOOGLE CALENDAR")
        print("TOOLS: Calculator | Memory Search | RAG Search | Today's Schedule | Create Event")
        print(f"CALENDAR: {CALENDAR_ID} | TIME ZONE: {TIMEZONE_NAME}")
        print("Calendar sign-in happens on the first calendar tool use")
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
