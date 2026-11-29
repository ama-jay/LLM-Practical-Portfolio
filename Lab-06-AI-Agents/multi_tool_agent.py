"""Windows multi-tool lab agent: LangChain + Ollama."""

import fnmatch
import os
import operator
import platform
import re
import subprocess
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

import psutil
import pyautogui
import pygetwindow as gw
import pyperclip
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama


# STEP 4: Initialize the LLM
llm = ChatOllama(model="llama3.2:3b", temperature=0)


# STEP 5: Define tools
@tool
def calculator(expression: str) -> str:
    """Open Windows Calculator and perform one arithmetic operation.
    Pass an expression such as '25 * 4', '5 + 6', or '100 / 5'.
    """
    print("[Tool] Calculator")
    match = re.fullmatch(
        r"\s*(\d+(?:\.\d+)?)\s*([+\-*/])\s*(\d+(?:\.\d+)?)\s*",
        expression,
    )
    if not match:
        return "Use two non-negative numbers and one operator, e.g. 25 * 4."

    left, symbol, right = match.groups()
    a, b = Decimal(left), Decimal(right)
    if symbol == "/" and b == 0:
        return "Cannot divide by zero."

    arithmetic = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv,
    }
    result = arithmetic[symbol](a, b)
    key = {"+": "add", "-": "subtract", "*": "multiply", "/": "divide"}[symbol]

    try:
        subprocess.Popen(["calc.exe"])
        window = None
        for _ in range(20):
            matches = [
                w for w in gw.getWindowsWithTitle("Calculator")
                if w.title.strip() == "Calculator"
            ]
            if matches:
                window = matches[0]
                break
            time.sleep(0.5)

        if window is None:
            return "Could not find the Windows Calculator window."
        if window.isMinimized:
            window.restore()
        window.activate()
        time.sleep(0.7)
        pyautogui.hotkey("alt", "1")  # Standard Calculator mode
        time.sleep(0.3)
        pyautogui.press("esc")  # Clear previous calculation
        time.sleep(0.2)
        pyautogui.write(left, interval=0.12)
        pyautogui.press(key)
        time.sleep(0.2)
        pyautogui.write(right, interval=0.12)
        pyautogui.press("enter")
    except Exception as exc:
        return f"Calculator automation failed: {exc}"

    return f"Entered {left} {symbol} {right} into Calculator. Expected result: {result}."


@tool
def get_date_time() -> str:
    """Get the current date and local time from this computer."""
    print("[Tool] Date and Time")
    return datetime.now().strftime("%A, %d %B %Y, %I:%M:%S %p")


@tool
def open_notepad(text: str) -> str:
    """Open Windows Notepad and type the user's exact text into a new document."""
    print("[Tool] Notepad")
    try:
        subprocess.Popen(["notepad.exe"])
        window = None
        for _ in range(20):
            matches = gw.getWindowsWithTitle("Notepad")
            if matches:
                window = matches[-1]
                break
            time.sleep(0.5)
        if window is None:
            return "Notepad window could not be found."
        if window.isMinimized:
            window.restore()
        window.activate()
        time.sleep(0.6)
        pyautogui.hotkey("ctrl", "n")  # New blank document/tab
        time.sleep(0.4)
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        return f"Opened Notepad and entered: {text}"
    except Exception as exc:
        return f"Notepad automation failed: {exc}"


@tool
def search_files(directory: str, name_or_extension: str) -> str:
    """Search a directory recursively for files by name or extension.
    Examples: directory='D:\\MSC AI', name_or_extension='.pdf'
    or name_or_extension='test.txt'.
    """
    print("[Tool] File Search")
    folder = Path(directory).expanduser()
    if not folder.is_dir():
        return f"Directory does not exist: {folder}"
    term = name_or_extension.strip()
    if not term:
        return "Provide a filename or extension (for example .pdf)."
    if term.startswith("."):
        pattern = "*" + term
    elif "*" in term or "?" in term:
        pattern = term
    else:
        pattern = "*" + term + "*"

    found = []
    try:
        for entry in folder.rglob("*"):
            if entry.is_file() and fnmatch.fnmatch(entry.name.lower(), pattern.lower()):
                found.append(str(entry))
                if len(found) == 30:
                    break
    except OSError as exc:
        return f"Search failed: {exc}"

    if not found:
        return f"No matching files for {term!r} in {folder}."
    heading = f"Found these matching files (showing up to 30) in {folder}:"
    return heading + "\n" + "\n".join(found)


@tool
def create_text_file(directory: str, filename: str, content: str) -> str:
    """Create a new .txt file in the user-specified directory with exact content.
    Never overwrite an existing file. Example: directory='D:\\MSC AI',
    filename='test.txt', content='Hello World'.
    """
    print("[Tool] File Creation")
    folder = Path(directory).expanduser()
    if not folder.is_dir():
        return f"Directory does not exist: {folder}. Create the folder first."
    if Path(filename).name != filename or not filename.lower().endswith(".txt"):
        return "Filename must be a simple .txt filename, for example test.txt."
    target = folder / filename
    try:
        with target.open("x", encoding="utf-8") as out:
            out.write(content)
        return f"Created {target} with content: {content}"
    except FileExistsError:
        return f"File already exists; nothing was overwritten: {target}"
    except OSError as exc:
        return f"Could not create the file: {exc}"


@tool
def system_information() -> str:
    """Show this Windows computer's operating system, processor, CPU cores, and RAM."""
    print("[Tool] System Information")
    cpu = (os.environ.get("PROCESSOR_IDENTIFIER") or platform.processor()
           or "Processor name unavailable")
    total_ram_gb = psutil.virtual_memory().total / (1024 ** 3)
    return (
        f"Operating system: {platform.system()} {platform.release()}\n"
        f"Processor: {cpu}\n"
        f"Logical CPU cores: {psutil.cpu_count(logical=True)}\n"
        f"Installed RAM: {total_ram_gb:.2f} GB\n"
        f"Architecture: {platform.architecture()[0]}"
    )


# STEP 6: Register every tool
all_tools = [
    calculator,
    get_date_time,
    open_notepad,
    search_files,
    create_text_file,
    system_information,
]

agent = create_agent(
    model=llm,
    tools=all_tools,
    system_prompt=(
        "You are a Windows desktop lab assistant. Call the appropriate tool for "
        "every task. Never claim to have performed an action without a tool. "
        "For arithmetic, call calculator with a single expression like '25 * 4'. "
        "For today's date or time, call get_date_time. "
        "For writing in Notepad, call open_notepad with the requested text. "
        "For file searches, call search_files using the exact directory and "
        "extension/filename given by the user. "
        "For creating text files, call create_text_file using the exact "
        "directory, filename and content. "
        "For computer specs, call system_information. "
        "Do not invent paths, file results, or system specifications."
    ),
)


# STEPS 7 and 8: Execution loop and tests
if __name__ == "__main__":
    print("Multi-Tool AI Agent ready. Type 'exit' to quit.")
    while True:
        user_input = input("\nYou: ").strip()
        if user_input.lower() in {"exit", "quit"}:
            break
        if not user_input:
            continue
        try:
            response = agent.invoke({"messages": [{"role": "user", "content": user_input}]})
            print("\nAgent:", response["messages"][-1].content)
        except Exception as exc:
            print("Error:", exc)
