import os
from typing import Any

from google.genai import types

from functions.get_file_content import get_file_content
from functions.get_files_info import get_files_info
from functions.run_python import run_python_file
from functions.write_file import write_file


TOOL_REGISTRY = {
    "get_files_info": get_files_info,
    "get_file_content": get_file_content,
    "run_python_file": run_python_file,
    "write_file": write_file,
}


def resolve_default_working_directory(explicit_dir: str | None = None) -> str:
    """Determine the target sandbox directory safely without fragile sys.argv side-effects."""
    if explicit_dir:
        os.makedirs(explicit_dir, exist_ok=True)
        return os.path.abspath(explicit_dir)
    if os.path.isdir("Calculator"):
        return os.path.abspath("Calculator")
    return os.getcwd()


def execute_tool(name: str, args: dict[str, Any] | None, target_directory: str) -> dict[str, Any]:
    """Execute a registered sandbox tool uniformly and return a structured payload."""
    fn = TOOL_REGISTRY.get(name)
    if fn is None:
        return {"error": f"Unknown function: {name}"}

    safe_args = dict(args or {})
    arg_pairs = [
        f'{k}="<{len(str(v))} chars>"' if k == "content" else f'{k}="{v}"'
        for k, v in safe_args.items()
    ]
    print(f"[Tool] {name}({', '.join(arg_pairs)})", flush=True)

    try:
        output = fn(working_directory=target_directory, **safe_args)
        return {"result": output}
    except TypeError as exc:
        return {"error": f"Invalid arguments for {name}: {exc}"}
    except Exception as exc:
        return {"error": f"Tool execution error in {name}: {exc}"}


def call_function(
    function_call: types.FunctionCall,
    verbose: bool = False,
    target_directory: str | None = None,
) -> types.Content:
    """Adapter wrapping execute_tool into a Gemini FunctionResponse Content part."""
    work_dir = target_directory or resolve_default_working_directory()
    payload = execute_tool(function_call.name, function_call.args, work_dir)
    return types.Content(
        role="user",
        parts=[
            types.Part.from_function_response(
                name=function_call.name,
                response=payload,
            )
        ],
    )
