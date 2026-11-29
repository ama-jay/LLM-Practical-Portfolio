
# STEP 3: Import libraries
import re
import time
import subprocess
import operator
from decimal import Decimal

import pyautogui
import pygetwindow as gw

from langchain_ollama import ChatOllama
from langchain.agents import create_agent
from langchain.tools import tool


# STEP 4: Initialize the LLM
llm = ChatOllama(
    model="llama3.2:3b",
    temperature=0
)


# STEP 5: Create the Calculator Tool
@tool
def calculator(expression: str) -> str:
    """Open Windows Calculator and calculate a simple expression.
    Use two positive numbers and one operator: +, -, *, or /.
    Example: 25 * 4
    """

    match = re.fullmatch(
        r"\s*(\d+(?:\.\d+)?)\s*([+\-*/])\s*(\d+(?:\.\d+)?)\s*",
        expression
    )

    if not match:
        return "Use a format such as 25 * 4 or 100 / 5."

    left, op, right = match.groups()
    a, b = Decimal(left), Decimal(right)

    if op == "/" and b == 0:
        return "Cannot divide by zero."

    operations = {
        "+": operator.add,
        "-": operator.sub,
        "*": operator.mul,
        "/": operator.truediv
    }

    result = operations[op](a, b)

    # Open Windows Calculator
    subprocess.Popen(["calc.exe"])

    # Wait for the Calculator window
    windows = []
    for _ in range(20):
        windows = [
            w for w in gw.getWindowsWithTitle("Calculator")
            if w.title.strip() == "Calculator"
        ]
        if windows:
            break
        time.sleep(0.5)

    if not windows:
        return "Calculator window could not be found."

    try:
        window = windows[0]

        if window.isMinimized:
            window.restore()

        window.activate()
        time.sleep(0.5)

        # Automatically enter the calculation
        pyautogui.press("esc")
        pyautogui.write(left, interval=0.1)
        pyautogui.write(op, interval=0.1)
        pyautogui.write(right, interval=0.1)
        pyautogui.press("enter")

    except Exception as error:
        return f"Calculator automation failed: {error}"

    return (
        f"Entered {left} {op} {right} in Windows Calculator. "
        f"Calculated result: {result}"
    )


# STEP 6: Register the tool with the LLM
agent = create_agent(
    model=llm,
    tools=[calculator],
    system_prompt=(
        "You are a calculator assistant. "
        "For every arithmetic request, call the calculator tool. "
        "Convert requests into expressions such as 25 * 4. "
        "Report the tool result to the user."
    )
)


# STEP 7: Agent Execution Loop
print("AI Calculator Agent is ready!")
print("Type 'exit' to stop.")

history = []

while True:
    question = input("\nYou: ").strip()

    if question.lower() == "exit":
        print("Goodbye!")
        break

    if not question:
        continue

    history.append({
        "role": "user",
        "content": question
    })

    try:
        response = agent.invoke({
            "messages": history
        })

        history = response["messages"]
        print("\nAgent:", history[-1].content)

    except Exception as error:
        print("Error:", error)
        history.pop()
