"""Durable proof that every declared platform passed the fast-mode close gate."""

import hashlib
import re
import tempfile
from pathlib import Path


def receipt_path(workspace, platform):
    return workspace / "evidence" / f"quick-completion.{platform}.md"


def receipt_text(intent, platform):
    return (
        "# Fast-mode completion\n\n"
        f"Platform: {platform}\n"
        "Gate: check-quick-change.sh --complete\n"
        "Exit status: 0\n"
        f"Intent SHA-256: {hashlib.sha256(intent).hexdigest()}\n"
    )


def declared_platforms(text):
    matches = re.findall(r"^\*\*Platforms\*\*:[ \t]*(.+)$", text, re.M)
    if len(matches) != 1:
        return set()
    platforms = {p.strip().lower() for p in re.split(r"[,/+]| and ", matches[0])}
    return platforms if platforms and platforms <= {"android", "ios"} else set()


def clear_receipt(workspace, platform):
    path = receipt_path(workspace, platform)
    if path.parent.is_symlink():
        raise ValueError("completion receipt directory is a symlink")
    path.unlink(missing_ok=True)


def record_success(workspace, platform, checked_intent):
    if platform not in declared_platforms(checked_intent):
        return  # Legacy records without a platform declaration are not eligible.
    intent = (workspace / "intent.md").read_bytes()
    if intent.decode("utf-8").replace("\r\n", "\n") != checked_intent:
        raise ValueError("intent.md changed during the close gate")
    path = receipt_path(workspace, platform)
    if path.parent.is_symlink():
        raise ValueError("completion receipt directory is a symlink")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        handle.write(receipt_text(intent, platform))
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def fast_complete(workspace: Path):
    path = workspace / "intent.md"
    if not path.is_file() or path.is_symlink() or (workspace / "evidence").is_symlink():
        return False
    intent = path.read_bytes()
    text = intent.decode("utf-8")
    if re.findall(r"^\*\*Mode\*\*:[ \t]*(\S+)[ \t]*$", text, re.M) != ["fast"]:
        return False
    statuses = re.findall(r"^\*\*Status\*\*:[ \t]*(.+)$", text, re.M)
    if len(statuses) != 1 or not re.fullmatch(r"Archived — \d{4}-\d{2}-\d{2}", statuses[0].strip()):
        return False
    platforms = declared_platforms(text)
    return bool(platforms) and all(
        receipt_path(workspace, p).is_file()
        and not receipt_path(workspace, p).is_symlink()
        and receipt_path(workspace, p).read_text(encoding="utf-8") == receipt_text(intent, p)
        for p in platforms
    )
