import os
from google.genai import types
from functions.sandbox import resolve_safe_path


def get_files_info(working_directory: str, directory: str = ".") -> str:
    """List files and subdirectories within the sandboxed working directory."""
    _, real_directory, err = resolve_safe_path(working_directory, directory)
    if err:
        return err
    if not os.path.exists(real_directory):
        return f"Error: '{directory}' does not exist"
    if not os.path.isdir(real_directory):
        return f"Error: '{directory}' is not a directory"

    lines = []
    for entry in sorted(os.listdir(real_directory)):
        entry_path = os.path.join(real_directory, entry)
        is_dir = os.path.isdir(entry_path)
        size = os.path.getsize(entry_path) if os.path.exists(entry_path) else 0
        lines.append(f"- {entry}: file_size={size} bytes, is_dir={is_dir}")
    return "\n".join(lines) if lines else "(empty directory)"


schema_get_files_info = types.FunctionDeclaration(
    name="get_files_info",
    description="Lists files in a specified directory relative to the working directory, providing file size and directory status.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "directory": types.Schema(
                type=types.Type.STRING,
                description="Directory path relative to working directory (defaults to '.')",
            ),
        },
    ),
)
