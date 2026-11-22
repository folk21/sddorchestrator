"""Exact in-memory replacements; never write model-proposed content to disk."""

from sddorchestrator.mo_changes.api import ChangeValidationError


def replace_once(original: bytes, old_text: str, new_text: str) -> bytes:
    """Replace one exact UTF-8 byte span, refusing missing or duplicate matches."""
    if not old_text or "\x00" in old_text or "\x00" in new_text:
        raise ChangeValidationError("INVALID_REPLACEMENT")
    old = old_text.encode("utf-8")
    new = new_text.encode("utf-8")
    count = original.count(old)
    if count != 1:
        raise ChangeValidationError("STALE_FRAGMENT" if count == 0 else "AMBIGUOUS_FRAGMENT")
    return original.replace(old, new, 1)
