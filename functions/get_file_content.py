import os
from google.genai import types
from functions.sandbox import resolve_safe_path

MAX_CHARS = 10000


def get_file_content(working_directory: str, file_path: str) -> str:
    """Safely read up to MAX_CHARS from a UTF-8 file inside working_directory."""
    _, real_file_path, err = resolve_safe_path(working_directory, file_path)
    if err:
        return err
    if not os.path.isfile(real_file_path):
        return f"Error: '{file_path}' is not a file"
    try:
        with open(real_file_path, "r", encoding="utf-8", errors="replace") as file:
            content = file.read(MAX_CHARS + 1)
            if len(content) > MAX_CHARS:
                return content[:MAX_CHARS] + "\n[...truncated at 10,000 chars...]"
            return content
    except Exception as exc:
        return f"Error: '{file_path}' could not be read: {exc}"


schema_get_file_content = types.FunctionDeclaration(
    name="get_file_content",
    description="Returns the contents of a file relative to the working directory (up to 10,000 characters).",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        required=["file_path"],
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="Path to the file relative to the working directory",
            ),
        },
    ),
)
