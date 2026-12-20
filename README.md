# Gemini Sandbox Developer: Autonomous CLI AI Coding Agent

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/ansh1325/AI-AGENT-CLI-CODING)
[![LinkedIn Demo](https://img.shields.io/badge/Demo-LinkedIn%20Video-0A66C2?logo=linkedin)](https://lnkd.in/p/gKcx6-aW)

An elegant, production-grade CLI AI software engineering agent built using Python and the official Google GenAI SDK. Powered by a **10-model Gemini fallback cascade**, this agent operates within a multi-turn ReAct (Reasoning and Acting) execution loop (up to 20 iterations), featuring sandboxed local file system analysis, autonomous code writing, and subprocess code verification.

---



## 🚀 Key Capabilities

*   **Multi-Turn Agentic Reasoning:** Employs an iterative execution loop (up to 20 iterations) to discover directories, read files, plan implementations, write modifications, and run unit tests.
*   **Secure Directory Sandboxing:** Prevents path traversal vulnerabilities (`../`) and system corruption. All file modifications and subprocess executions are structurally confined to the target working directory (`30s` timeout, `10,000`-char read cap).
*   **10-Model Resilient Failover:** Rotates smoothly across fallback Gemini models on `404` / `429` quota exhaustion with automatic backoff.
*   **Structured Tool Integration:** Utilizes native Gemini function-calling schemas (`types.FunctionDeclaration`) rather than fragile regex-parsing of raw text.
*   **Real-time Diagnostics:** Supports a `--verbose` logging mode to track prompt token metrics, candidate token metrics, and active tool calls.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    User(["User Prompt"]) --> Main["main.py Orchestrator"]
    Main --> Gemini{"Gemini 10-Model Cascade"}
    
    subgraph Loop["Tool Call Evaluation Loop (Max 20 Iterations)"]
        Gemini -->|"Returns Tool Calls"| Router["call_function.py Router"]
        Router -->|"Safe Path Containment"| Tools["4 FunctionDeclaration Tools"]
        Tools -->|"Executes inside Sandbox"| Sandbox[("Target Sandbox Directory")]
        Sandbox -->|"Stdout / Stderr / Exit Code"| Tools
        Tools -->|"Formatted Tool Response"| Main
        Main -->|"Appends Context"| Gemini
    end
    
    Gemini -->|"Final Answer"| User
```

The system runs a **ReAct loop**:
1. The user launches [main.py](./main.py) with a task.
2. The orchestrator prepares the system instructions and starts a generating session using Gemini 2.5 Flash.
3. The model reviews its available tools and decides what tools to call (e.g. `get_files_info` or `get_file_content`).
4. [call_function.py](./call_function.py) routes and executes these actions within the isolated [Calculator](./Calculator) directory.
5. The result is returned to the model as a `tool` role message.
6. This cycle repeats until the agent determines the task is complete and outputs the final solution.

---

## 📂 Repository Tour

This repository is designed with modularity, separating agent-execution logic from the target workspace sandbox:

*   [main.py](./main.py): The primary orchestrator. Configures the system instructions, initializes the Gemini client, registers schemas, and controls the execution loop.
*   [call_function.py](./call_function.py): The routing hub that maps the agent's function-calling requests to concrete Python tools while enforcing the sandbox directory scope.
*   [tests.py](./tests.py): A test script to verify functions are resolving files and catching out-of-bounds traversal requests.
*   [pyproject.toml](./pyproject.toml): Configures project metadata and locks dependencies (`google-genai` and `python-dotenv`).

### 🛠️ Agent Tools (Sub-modules)
The core agent features are modularized within the `functions/` directory:
*   [functions/get_files_info.py](./functions/get_files_info.py): Lists files in a given directory, returning file sizes and directory statuses.
*   [functions/get_file_content.py](./functions/get_file_content.py): Reads and returns the content of files (safely truncating output to `10,000` characters to protect context length).
*   [functions/run_python.py](./functions/run_python.py): Spawns a subprocess to execute Python files, capturing stdout and stderr. Includes a `30-second` safety timeout.
*   [functions/write_file.py](./functions/write_file.py): Writes source code modifications, automatically creating intermediate directories if they do not exist.

### 🧪 Target Sandbox (`Calculator/`)
The agent is restricted to working in this environment. It contains a mini-application:
*   [Calculator/main.py](./Calculator/main.py): Entry point for the calculator, displaying JSON outputs.
*   [Calculator/pkg/calculator.py](./Calculator/pkg/calculator.py): Evaluates mathematical expression strings using Dijkstra's Shunting-yard algorithm.
*   [Calculator/pkg/render.py](./Calculator/pkg/render.py): Formats computation results into standardized JSON outputs.
*   [Calculator/tests.py](./Calculator/tests.py): Standard suite of unit tests for verifying arithmetic capabilities.

---

## ⚙️ Getting Started & Codespaces Guide

### ☁️ Run in Cloud (1-Click GitHub Codespaces)
The fastest way to test the agent without installing Python, Docker, or dependencies on your machine:

1. Click the **[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/ansh1325/AI-AGENT-CLI-CODING)** badge.
2. In the cloud terminal that automatically opens, export your free Gemini API key:
   ```bash
   export GEMINI_API_KEY="your_api_key_here"
   ```
3. Run the agent on the built-in sandbox or any custom project!

---

## 🚀 Execution & Usage Guide

### 1. Test in Built-in Sandbox (`Calculator/`)
Ask the agent to autonomously find a bug, refactor code, and verify via unit tests:
```bash
python main.py "Locate Calculator, run tests.py to verify it works, then add power '**' support to calculator.py and update tests to verify it works."
```

### 2. Run on ANY Custom Project Directory
You are not limited to the sample sandbox. Pass any project directory path as an argument:
```bash
# Syntax: python main.py "<prompt>" <path/to/directory>

# Example A: Create and test a new module in a custom folder
mkdir my_project
python main.py "Create a fibonacci module in math_utils.py, then create test_math.py with unit tests and run it" ./my_project

# Example B: Audit and review the current repository
python main.py "Analyze all python files in this project and report any missing docstrings or potential bugs" .
```

### 3. Verbose Diagnostic Mode
Inspect the agent's internal tool calls, token usage metrics, and prompt token counts in real time:
```bash
python main.py "Run tests and tell me if they pass" --verbose
```

---

### 💻 Local Setup (Alternative)
### 📋 Prerequisites
*   Python 3.12 or newer
*   A Gemini API Key (obtained from [Google AI Studio](https://aistudio.google.com/))
*   [uv](https://github.com/astral-sh/uv) (recommended) or `pip`

### 🔧 Installation
Clone the repository and install dependencies:

```bash
# Install dependencies using uv
uv sync

# Or using standard pip
pip install -r requirements.txt
```

### 🔑 Environment Setup
Create a `.env` file in the root directory:
```env
GEMINI_API_KEY=your_gemini_api_key_here
```

---

## 💡 Architectural Choices

### 1. Robust Path Resolution & Traversals Prevention
**Q: How does the agent prevent write operations or commands on the host machine?**
Every tool resolves pathways using `os.path.abspath`. The path resolver checks if the targeted resource resides within the absolute path of the sandbox directory:
```python
abs_working_dir = os.path.abspath(working_directory)
abs_file_path = os.path.abspath(os.path.join(working_directory, file_path))

if not abs_file_path.startswith(abs_working_dir):
    return f"Error: '{file_path}' is not in working directory"
```
If a path escapes the boundary (e.g. `../etc/passwd`), the operation halts and returns an error immediately.

### 2. High-Performance Context Management
**Q: How do you handle large files that could bloat the LLM's context window?**
In [functions/get_file_content.py](./functions/get_file_content.py), file content retrieval is capped at `10,000` characters. If a file is exceptionally large, the tool yields a truncated response with `[...truncated...]`. This keeps the API response compact, saving prompt costs and keeping response speeds fast.

### 3. Iteration Limits and Self-Correction
**Q: What prevents the agent from running indefinitely if it encounters a persistent bug?**
The execution loop in [main.py](./main.py) features a hard limit of `max_iter = 20`. If the agent cannot solve an issue within 20 turns, the loop terminates. If a script fails during execution, the stderr output is piped back to the Gemini model in the next message, allowing the agent to read the error stack trace, correct its own code, write a fix, and run the tests again.
