"""Validation errors: a path into the data plus a message, and the
exception carrying every one collected in a single pass.
"""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["Error", "SchemaError", "format_path"]


@dataclass(frozen=True)
class Error:
    """One problem, at ``path`` (a tuple of dict keys and/or list
    indices, root is ``()``)."""

    path: tuple[object, ...]
    message: str

    def __str__(self) -> str:
        location = format_path(self.path)
        return f"{location}: {self.message}" if location else self.message


def format_path(path: tuple[object, ...]) -> str:
    """``("user", "addresses", 0, "zip")`` -> ``"user.addresses[0].zip"``.

    The root path ``()`` formats as the empty string, not ``"."`` or
    ``"<root>"`` - a caller prepending it to a message would otherwise
    need a special case for the single most common path of all.
    """
    parts: list[str] = []
    for key in path:
        if isinstance(key, int):
            parts.append(f"[{key}]")
        elif parts:
            parts.append(f".{key}")
        else:
            parts.append(str(key))
    return "".join(parts)


class SchemaError(ValueError):
    """Raised by ``Schema.validate_or_raise()``; carries every error
    found, not just the first."""

    def __init__(self, errors: list[Error]) -> None:
        self.errors = errors
        summary = "; ".join(str(error) for error in errors)
        super().__init__(f"{len(errors)} validation error(s): {summary}")
