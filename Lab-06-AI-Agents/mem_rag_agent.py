"""Part B: LangChain AI agent with short-term and SQLite long-term memory.

Requirements:
    pip install -U langchain langchain-ollama langgraph-checkpoint-sqlite
    ollama pull llama3.2:3b

Run with: python mem_rag_agent.py
"""

import re
import sqlite3
from decimal import Decimal
from pathlib import Path

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.sqlite import SqliteSaver


# One SQLite file holds conversation checkpoints AND useful user facts.
DB_FILE = Path(__file__).with_name("agent_memory.sqlite")
THREAD_ID = "student_lab_conversation"  # Keep stable to resume this chat after restart.


def initialize_memory_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS user_facts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fact TEXT NOT NULL UNIQUE,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )


def save_fact_if_present(text: str) -> bool:
    """Save simple, explicitly stated facts for this lab's memory examples.

    Note: This is rule-based extraction, not a general AI fact extractor.
    """
    stripped = text.strip()
    patterns = [
        r"(?i)^my name is\s+.+$",
        r"(?i)^i live in\s+.+$",
        r"(?i)^i study\s+.+$",
        r"(?i)^my favo(?:u)?rite\s+.+?\s+is\s+.+$",
        r"(?i)^remember (?:that )?.+$",
    ]
    fact = stripped.rstrip(" .!?;")
    if not any(re.fullmatch(pattern, fact) for pattern in patterns):
        return False
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("INSERT OR IGNORE INTO user_facts(fact) VALUES (?)", (fact,))
    return True


# TOOL 1: Calculator
@tool
def calculator(expression: str) -> str:
    """Calculate one arithmetic expression using +, -, * or /.
    Input examples: '25 * 4', '5 + 6', '-2.5 / 5'.
    """
    match = re.fullmatch(
        r"\s*(-?\d+(?:\.\d+)?)\s*([+*/-])\s*(-?\d+(?:\.\d+)?)\s*",
        expression,
    )
    if not match:
        return "Supported format: two numbers and one operator, e.g. 25 * 4."

    a_string, operator, b_string = match.groups()
    a, b = Decimal(a_string), Decimal(b_string)
    if operator == "/" and b == 0:
        return "Error: cannot divide by zero."

    result = {
        "+": lambda: a + b,
        "-": lambda: a - b,
        "*": lambda: a * b,
        "/": lambda: a / b,
    }[operator]()
    return f"{a_string} {operator} {b_string} = {result}"


# TOOL 2: Memory Search
@tool
def memory_search(query: str) -> str:
    """Search personal facts the user previously asked to remember or stated.
    Use this tool for questions such as 'What is my name?' or
    'What do you remember about me?'.
    """
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute(
            "SELECT fact FROM user_facts ORDER BY id DESC LIMIT 200"
        ).fetchall()

    if not rows:
        return "There are no saved user facts yet."

    stop_words = {"what", "which", "who", "where", "when", "is", "are", "the",
                  "my", "me", "i", "do", "you", "know", "about", "tell", "please"}
    terms = [word for word in re.findall(r"[a-z0-9]+", query.lower())
             if word not in stop_words]

    ranked = []
    for (fact,) in rows:
        score = sum(term in fact.lower() for term in terms)
        if score:
            ranked.append((score, fact))

    if not terms or "remember" in query.lower() or "saved" in query.lower():
        matched = [fact for (fact,) in rows[:10]]
    else:
        matched = [fact for _, fact in sorted(ranked, reverse=True)[:10]]

    if not matched:
        return "No matching user fact was found in SQLite memory."
    return "Saved user information:\n" + "\n".join(f"- {fact}" for fact in matched)


def main():
    initialize_memory_db()

    # STEP: Initialize the local LLM
    llm = ChatOllama(model="llama3.2:3b", temperature=0)

    # STEP: Short-term chat history is checkpointed into SQLite.
    with SqliteSaver.from_conn_string(str(DB_FILE)) as checkpointer:
        agent = create_agent(
            model=llm,
            tools=[calculator, memory_search],
            checkpointer=checkpointer,
            system_prompt=(
                "You are a friendly student AI agent with two tools: Calculator and "
                "Memory Search. Use calculator for arithmetic. If the user asks "
                "about a previously shared personal fact, call memory_search. "
                "Use the conversation history for natural follow-up questions. "
                "Never invent personal details when the stored facts do not contain them."
            ),
        )

        # The same thread_id keeps the chat history across sessions.
        config = {"configurable": {"thread_id": THREAD_ID}}

        print("=" * 42)
        print("INTELLIGENT STUDENT AI AGENT")
        print("SHORT-TERM MEMORY: SQLite checkpoints")
        print("LONG-TERM MEMORY: SQLite saved facts")
        print("WORKING MEMORY: current request/tool results")
        print(f"DATABASE: {DB_FILE}")
        print("Type 'exit' to quit")
        print("=" * 42)

        while True:
            question = input("\nYou: ").strip()
            if question.lower() in {"exit", "quit"}:
                print("Goodbye! SQLite memory has been saved.")
                break
            if not question:
                continue

            if save_fact_if_present(question):
                print("[Saved fact to long-term SQLite memory]")

            try:
                # DO NOT pass old history again: SqliteSaver restores it for us.
                result = agent.invoke(
                    {"messages": [{"role": "user", "content": question}]},
                    config=config,
                )
                print("Agent:", result["messages"][-1].content)
            except Exception as exc:
                print("Error:", exc)
                print("Check that Ollama is running and llama3.2:3b is installed.")


if __name__ == "__main__":
    main()
