from langchain_core.tools import tool
from pathlib import Path

root = Path(__file__).resolve().parent.parent

IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "dist", "build"}
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".webp",
    ".pdf", ".zip", ".tar", ".gz", ".whl", ".exe", ".dll", ".so", ".bin",
    ".pyc", ".pyo", ".lock", ".sqlite", ".db",
}


@tool
def list_files(relative_path: str = "target_repo") -> dict:
    """Build a file-to-line-count manifest for source files inside a folder.

    Returns a dictionary mapping file paths (relative to the project root)
    to their line counts, skipping ignored directories and binary files.

    Args:
        relative_path: Folder to scan, relative to the project root.
    """
    try:
        clean_path = relative_path.lstrip("/\\")
        repo_path = (root / clean_path).resolve()

        if not repo_path.exists():
            return {"success": False, "file_manifest": {}, "error": "directory does not exist"}

        file_manifest: dict[str, int] = {}
        for file_path in sorted(repo_path.rglob("*")):
            if not file_path.is_file():
                continue

            rel = file_path.relative_to(root)
            if any(part in IGNORED_DIRS for part in rel.parts):
                continue

            if file_path.suffix.lower() in BINARY_EXTENSIONS:
                continue

            try:
                content = file_path.read_text(encoding="utf-8")
                file_manifest[rel.as_posix()] = len(content.splitlines())
            except UnicodeDecodeError:
                continue

        if not file_manifest:
            return {"success": False, "file_manifest": {}, "error": "no valid source files found"}

        return {"success": True, "file_manifest": file_manifest, "error": None}

    except Exception as e:
        return {"success": False, "file_manifest": {}, "error": str(e)}