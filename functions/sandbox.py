import os


def resolve_safe_path(working_directory: str, target_path: str = ".") -> tuple[str, str, str | None]:
    """Resolve and validate that target_path stays strictly inside working_directory."""
    real_working_dir = os.path.realpath(os.path.abspath(working_directory))
    candidate = target_path if target_path is not None else "."
    joined = os.path.join(real_working_dir, candidate)
    real_target = os.path.realpath(os.path.abspath(joined))

    try:
        inside = os.path.commonpath([real_working_dir, real_target]) == real_working_dir
    except ValueError:
        inside = False

    if not inside:
        return real_working_dir, real_target, f"Error: '{target_path}' escapes working directory"
    return real_working_dir, real_target, None
