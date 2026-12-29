import os
from google.genai import types
from functions.sandbox import resolve_safe_path


def write_file(working_directory: str, file_path: str, content: str) -> str:
    """Safely write content to a file strictly inside working_directory."""
    _, real_file_path, err = resolve_safe_path(working_directory, file_path)
    if err:
        return err

    parent_dir = os.path.dirname(real_file_path)
    if parent_dir and not os.path.isdir(parent_dir):
        try:
            os.makedirs(parent_dir, exist_ok=True)
        except Exception as exc:
            return f"Error: Could not create directory '{parent_dir}': {exc}"

    try:
        with open(real_file_path, "w", encoding="utf-8") as file:
            file.write(content)
        return f"Successfully wrote {len(content)} characters to '{file_path}'"
    except Exception as exc:
        return f"Error: Failed to write to '{file_path}': {exc}"


schema_write_file = types.FunctionDeclaration(
    name="write_file",
    description="Writes UTF-8 content to a file inside the working directory, creating parent directories if needed.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        required=["file_path", "content"],
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="Target file path relative to the working directory",
            ),
            "content": types.Schema(
                type=types.Type.STRING,
                description="Full text content to write to the file",
            ),
        },
    ),
)
