import os
import subprocess
import sys
from google.genai import types
from functions.sandbox import resolve_safe_path

MAX_OUTPUT_CHARS = 8000


def run_python_file(
    working_directory: str, file_path: str, args: list[str] | None = None
) -> str:
    """Execute a Python file inside working_directory with a 30s timeout and preserve stdout/stderr."""
    real_working_dir, real_file_path, err = resolve_safe_path(working_directory, file_path)
    if err:
        return err
    if not os.path.isfile(real_file_path):
        return f"Error: '{file_path}' is not a file"
    if not file_path.endswith(".py"):
        return f"Error: '{file_path}' is not a python file"

    try:
        rel_path = os.path.relpath(real_file_path, real_working_dir)
        cmd = [sys.executable, rel_path]
        if args:
            cmd.extend(str(a) for a in args)

        output = subprocess.run(
            cmd,
            cwd=real_working_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            timeout=30,
        )

        stdout = (output.stdout or "").strip()
        stderr = (output.stderr or "").strip()
        parts = [f"EXIT_CODE: {output.returncode}"]
        if stdout:
            parts.append(f"STDOUT:\n{stdout[:MAX_OUTPUT_CHARS]}")
        if stderr:
            parts.append(f"STDERR:\n{stderr[:MAX_OUTPUT_CHARS]}")
        if not stdout and not stderr and output.returncode == 0:
            parts.append("No output produced.")
        return "\n".join(parts)
    except subprocess.TimeoutExpired:
        return f"Error: Execution of '{file_path}' timed out after 30 seconds."
    except Exception as exc:
        return f"Error executing python file '{file_path}': {exc}"


schema_run_python_file = types.FunctionDeclaration(
    name="run_python_file",
    description="Runs a Python file inside the sandboxed working directory and returns exit code, stdout, and stderr.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        required=["file_path"],
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="Python file path relative to the working directory",
            ),
            "args": types.Schema(
                type=types.Type.ARRAY,
                description="Optional CLI arguments to pass to the script",
                items=types.Schema(
                    type=types.Type.STRING,
                    description="CLI argument string",
                ),
            ),
        },
    ),
)
