"""Resolve explicitly retired capability snapshots for historical validation."""

from pathlib import Path


def archive_for(root: Path, filename: str) -> Path | None:
    """Recognize a single, explicitly retired snapshot in the change archive."""
    name = Path(filename)
    if name.name != filename or name.suffix != ".md":
        return None
    matches = []
    for path in (root / "docs/changes").glob(f"*/{filename}"):
        if not path.resolve().is_relative_to((root / "docs/changes").resolve()):
            continue
        content = path.read_text(encoding="utf-8").splitlines()
        if (any(line.startswith("> Retired from the active product requirements on ") for line in content)
                and f"**Capability ID**: `{name.stem}`" in content):
            matches.append(path)
    return matches[0] if len(matches) == 1 else None
