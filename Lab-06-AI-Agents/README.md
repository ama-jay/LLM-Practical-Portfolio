# Lab 06 - Building a Tool Using AI Agent with Ollama - 14/11/2026



## 1. Environment Setup



- Used Ollama to run the local LLM .

- Used LangChain to create AI agents and register tools.

- Used qwen3-embedding:0.6b for RAG retrieval.

- Activated the existing Python virtual environment.



![Ollama Models](screenshots/01_ollama_models.png)



## 2. Part A - Calculator Agent



- Initialized the local LLM using ChatOllama.

- Created and registered a Calculator Tool.

- Used PyAutoGUI and PyGetWindow to operate Windows Calculator.

- Automatically opened the calculator and performed calculations.



![Calculator Agent](screenshots/02_calculator_agent.png)



### Multiple Tools Exercise



Extended the AI agent with six tools.



**Calculator Tool:** Performs mathematical calculations.



![Calculator](screenshots/03_multi_calculator.png)



**Date and Time Tool:** Retrieves the current system date and time.



![Date and Time](screenshots/04_date_time.png)



**Notepad Tool:** Opens Notepad and writes user provided text.



![Notepad](screenshots/05_notepad.png)



**File Search Tool:** Searches files by name or extension within a directory.



![File Search](screenshots/06_file_search.png)



**File Creation Tool:** Creates text files with user provided content without overwriting existing files.



![File Creation](screenshots/07_file_creation.png)



**System Information Tool:** Retrieves operating system, processor, CPU cores and RAM information.



![System Information](screenshots/08_system_information.png)



## 3. Part B - AI Agent with Memory



- Implemented SQLite based memory.

- Short term memory maintains conversation context.

- Long term memory stores user information.

- Memory Search Tool retrieves previously stored information.

- Tested persistent memory by restarting the agent.

- Retained the Calculator Tool.



### SQLite Memory



![SQLite Memory](screenshots/09_sqlite_memory.png)



### Persistent Memory



![Persistent Memory](screenshots/10_persistent_memory.png)



### Calculator Tool



![Memory Calculator](screenshots/11_memory_calculator.png)



## 4. Part C - RAG AI Agent



- Integrated the existing RAG pipeline from Lab 5.

- Reused the existing ChromaDB vector database.

- Used Qwen3 embeddings for similarity search.

- Retrieved relevant university information from PDF documents.

- Included document sources and page numbers in retrieved evidence.

- Registered three tools - Calculator, Memory Search and RAG Search.



### RAG Initialization



![RAG Initialization](screenshots/12_rag_initialization.png)



### Calculator Tool



![RAG Calculator](screenshots/13_rag_calculator.png)



### Memory Search Tool



![RAG Memory](screenshots/14_rag_memory.png)



### RAG Search Tool



![RAG Search](screenshots/15_rag_search.png)



## 5. Part D - Google Calendar Agent



- Integrated Google Calendar API.

- Configured Google OAuth 2.0 authentication.

- Added two calendar tools to the existing agent.

- Implemented event creation with user confirmation.

- Implemented today's schedule retrieval.

- Configured the Asia/Colombo timezone.



### Calendar Agent Initialization



![Calendar Agent](screenshots/16_calendar_agent_initialization.png)



### Create Calendar Event



![Create Event](screenshots/17_create_calendar_event.png)



### Google Calendar Verification



![Google Calendar Event](screenshots/18_google_calendar_event.png)



### Check Today's Schedule



![Check Schedule](screenshots/19_check_schedule.png)



## 6. Agent Development Comparison



| Part | Number of Tools | Main Functionality |

|---|---:|---|

| Part A - Calculator | 1 | Automated calculations |

| Part A - Multi Tool | 6 | Windows desktop automation |

| Part B | 2 | Calculation and persistent memory |

| Part C | 3 | Calculation, memory and RAG retrieval |

| Part D | 5 | Calculation, memory, RAG and calendar management |



## Security and Privacy



- Excluded OAuth credentials and tokens using .gitignore.

- Excluded SQLite databases containing personal information.

- Required user confirmation before creating calendar events.





## Learning Outcomes



- Understood AI agents and tool calling.

- Implemented agents with multiple tools.

- Developed short-term and long-term memory.

- Integrated RAG with an AI agent.

- Connected an AI agent to external APIs.

- Applied user confirmation and credential protection.


## Conclusion



Developed an AI agent progressively from a simple calculator agent

to an intelligent assistant with memory, RAG retrieval and Google

Calendar integration. 



***Learning Outcomes***


- Understood AI agents and tool calling.

- Implemented agents with multiple tools.

- Developed short term and long term memory.

- Integrated RAG with an AI agent.

- Connected an AI agent to external APIs.

- Applied user confirmation and credential protection.





