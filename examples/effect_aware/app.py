from pathlib import Path


def load_text(path: Path) -> str:
    """Read text from a path.

    Effects:
        filesystem-read
    """
    return path.read_text(encoding="utf-8")


def text_length(path: Path) -> int:
    """Count characters read from a path.

    Effects:
        filesystem-read
    """
    return len(load_text(path))
