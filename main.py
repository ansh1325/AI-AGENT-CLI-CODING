import argparse
import json
import os
import sys
import time
from typing import Any

import requests
from dotenv import load_dotenv
from google import genai
from google.genai import types

from call_function import execute_tool, resolve_default_working_directory
from functions.get_file_content import schema_get_file_content
from functions.get_files_info import schema_get_files_info
from functions.run_python import schema_run_python_file
from functions.write_file import schema_write_file

SYSTEM_PROMPT = """You are an expert CLI-based AI coding assistant, code reviewer, and software architect.

Your primary responsibilities are:
1. Code Review: Analyze code for bugs, security vulnerabilities, performance bottlenecks, and missing tests.
2. Coding Assistance: Write clean, modular, efficient, and well-tested code.
3. Contextual Verification: Inspect files with tools, make surgical edits, and ALWAYS run tests with run_python_file to verify your changes before declaring completion.

Guidelines:
- Be concise and terminal-friendly.
- Explain why each fix matters.
- Never guess file contents when you can read them with get_file_content.
"""

GEMINI_MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-3-flash-preview",
    "gemini-flash-latest",
]

GROQ_MODELS = [
    "qwen/qwen3.8-27b",
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
]

OPENROUTER_MODELS = [
    "openrouter/free",
    "google/gemma-4-31b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
]

OPENAI_TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_files_info",
            "description": "List files and directories inside the sandboxed working directory.",
            "parameters": {
                "type": "object",
                "properties": {"directory": {"type": "string", "description": "Relative directory path (default '.')"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_file_content",
            "description": "Read up to 10,000 characters from a file in the working directory.",
            "parameters": {
                "type": "object",
                "required": ["file_path"],
                "properties": {"file_path": {"type": "string", "description": "Relative file path"}},
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "write_file",
            "description": "Write UTF-8 text to a file in the working directory, creating directories as needed.",
            "parameters": {
                "type": "object",
                "required": ["file_path", "content"],
                "properties": {
                    "file_path": {"type": "string"},
                    "content": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python_file",
            "description": "Execute a Python script inside the working directory with a 30s timeout.",
            "parameters": {
                "type": "object",
                "required": ["file_path"],
                "properties": {
                    "file_path": {"type": "string"},
                    "args": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
    },
]


def _run_openai_compat_agent(
    provider_name: str,
    endpoint: str,
    api_key: str,
    models: list[str],
    prompt: str,
    work_dir: str,
    max_iter: int,
    verbose: bool = False,
    extra_headers: dict[str, str] | None = None,
) -> tuple[bool, str]:
    """Execute multi-turn tool-calling loop against OpenAI-compatible APIs (Groq / OpenRouter)."""
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)

    for turn in range(1, max_iter + 1):
        choice_msg = None
        usage = None
        used_model = None

        for model in models:
            try:
                resp = requests.post(
                    endpoint,
                    headers=headers,
                    json={
                        "model": model,
                        "messages": messages,
                        "tools": OPENAI_TOOL_SCHEMAS,
                        "tool_choice": "auto",
                        "temperature": 0.2,
                        "max_tokens": 1600,
                    },
                    timeout=35,
                )
                if resp.status_code >= 400:
                    if verbose:
                        print(f"  [{provider_name}/{model}] HTTP {resp.status_code}: {resp.text[:140]}")
                    continue
                body = resp.json()
                choice_msg = body["choices"][0]["message"]
                usage = body.get("usage", {})
                used_model = model
                print(f"[Turn {turn}/{max_iter}] {provider_name} ({model}) ready", flush=True)
                break
            except Exception as exc:
                if verbose:
                    print(f"  [{provider_name}/{model}] Error: {exc}")
                continue

        if choice_msg is None:
            return False, f"All {provider_name} models failed or rate-limited."

        if verbose and usage:
            print(
                f"  [Tokens] prompt={usage.get('prompt_tokens', '?')} "
                f"completion={usage.get('completion_tokens', '?')} total={usage.get('total_tokens', '?')}",
                flush=True,
            )

        messages.append(choice_msg)
        tool_calls = choice_msg.get("tool_calls") or []
        if not tool_calls:
            return True, (choice_msg.get("content") or "").strip()

        for tc in tool_calls:
            fn_info = tc.get("function") or {}
            fn_name = fn_info.get("name", "")
            raw_args = fn_info.get("arguments", "{}")
            try:
                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args or {})
            except Exception:
                parsed_args = {}
            payload = execute_tool(fn_name, parsed_args, work_dir)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.get("id", fn_name),
                    "content": json.dumps(payload),
                }
            )

    return False, f"Reached max iterations ({max_iter}) on {provider_name} ({used_model})."


def _run_gemini_agent(
    api_key: str, prompt: str, work_dir: str, max_iter: int, verbose: bool = False
) -> tuple[bool, str]:
    """Execute multi-turn tool-calling loop against Google Gemini SDK."""
    client = genai.Client(api_key=api_key)
    available_functions = types.Tool(
        function_declarations=[
            schema_get_files_info,
            schema_get_file_content,
            schema_run_python_file,
            schema_write_file,
        ]
    )
    config = types.GenerateContentConfig(
        tools=[available_functions],
        system_instruction=SYSTEM_PROMPT,
    )
    messages = [types.Content(role="user", parts=[types.Part(text=prompt)])]

    for turn in range(1, max_iter + 1):
        response = None
        for model in GEMINI_MODELS:
            try:
                response = client.models.generate_content(model=model, contents=messages, config=config)
                if response:
                    print(f"[Turn {turn}/{max_iter}] Gemini ({model}) ready", flush=True)
                    break
            except Exception as exc:
                if verbose:
                    print(f"  [Gemini/{model}] Error: {exc}")
                time.sleep(0.3)

        if response is None:
            return False, "All Gemini models failed or hit quota limits."

        if verbose and response.usage_metadata:
            print(
                f"  [Tokens] Prompt: {response.usage_metadata.prompt_token_count} | "
                f"Output: {response.usage_metadata.candidates_token_count}",
                flush=True,
            )

        for candidate in response.candidates or []:
            if candidate and candidate.content and candidate.content.parts:
                messages.append(candidate.content)

        if response.function_calls:
            for func_call in response.function_calls:
                payload = execute_tool(func_call.name, func_call.args, work_dir)
                messages.append(
                    types.Content(
                        role="user",
                        parts=[types.Part.from_function_response(name=func_call.name, response=payload)],
                    )
                )
        else:
            return True, (response.text or "").strip()

    return False, f"Reached max iterations ({max_iter}) on Gemini."


def run_agent(
    prompt: str,
    target_directory: str | None = None,
    max_iter: int = 20,
    provider: str = "auto",
    verbose: bool = False,
) -> str:
    """Run the sandboxed coding agent across Groq, Gemini, and OpenRouter with seamless failover."""
    load_dotenv()
    work_dir = resolve_default_working_directory(target_directory)
    print("\nAI Agent Started", flush=True)
    print(f"Target Workspace: {work_dir}", flush=True)
    print(f'Prompt: "{prompt}"\n', flush=True)

    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()

    runners: list[tuple[str, callable]] = []
    if groq_key:
        runners.append(
            (
                "groq",
                lambda: _run_openai_compat_agent(
                    "Groq",
                    "https://api.groq.com/openai/v1/chat/completions",
                    groq_key,
                    GROQ_MODELS,
                    prompt,
                    work_dir,
                    max_iter,
                    verbose,
                ),
            )
        )
    if gemini_key:
        runners.append(("gemini", lambda: _run_gemini_agent(gemini_key, prompt, work_dir, max_iter, verbose)))
    if openrouter_key:
        runners.append(
            (
                "openrouter",
                lambda: _run_openai_compat_agent(
                    "OpenRouter",
                    "https://openrouter.ai/api/v1/chat/completions",
                    openrouter_key,
                    OPENROUTER_MODELS,
                    prompt,
                    work_dir,
                    max_iter,
                    verbose,
                    extra_headers={"X-Title": "AI-Agent-CLI-Coding"},
                ),
            )
        )

    if provider != "auto":
        runners = [r for r in runners if r[0] == provider] + [r for r in runners if r[0] != provider]

    if not runners:
        raise RuntimeError(
            "No LLM API key configured. Set at least one of GROQ_API_KEY, GEMINI_API_KEY, or OPENROUTER_API_KEY in .env."
        )

    last_err = ""
    for _, runner in runners:
        ok, text = runner()
        if ok:
            print(f"\nSolution Complete:\n{text}\n", flush=True)
            return text
        last_err = text

    raise RuntimeError(f"All configured providers failed: {last_err}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Autonomous Sandboxed CLI AI Coding Agent")
    parser.add_argument("prompt", help="Coding, debugging, or review instruction")
    parser.add_argument("directory", nargs="?", default=None, help="Target sandbox directory (default: Calculator/)")
    parser.add_argument("--provider", choices=["auto", "groq", "gemini", "openrouter"], default="auto")
    parser.add_argument("--max-iter", type=int, default=20)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    try:
        run_agent(
            prompt=args.prompt,
            target_directory=args.directory,
            max_iter=args.max_iter,
            provider=args.provider,
            verbose=args.verbose,
        )
    except Exception as exc:
        print(f"Error: {exc}", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
