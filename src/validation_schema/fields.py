"""Field types: each knows how to coerce and validate one value, and
reports every problem it finds rather than stopping at the first.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from .errors import Error

__all__ = [
    "MISSING",
    "BoolField",
    "DictField",
    "Field",
    "FloatField",
    "IntField",
    "ListField",
    "StringField",
]


MISSING = object()


@dataclass
class Field:
    """Base class: ``required``, a ``default`` for when the value is
    absent, and arbitrary extra ``validators`` (each a callable taking the
    coerced value and returning an error message, or ``None`` if it's
    fine).
    """

    required: bool = True
    default: Any = MISSING
    validators: tuple[Callable[[Any], str | None], ...] = ()

    def validate(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        """Returns ``(coerced_value, errors)``. ``value`` is ``MISSING``
        when the key was absent from the input entirely - distinct from
        ``None``, which is a value that was actually present.
        """
        if value is MISSING:
            if self.default is not MISSING:
                return self.default, []
            if self.required:
                return MISSING, [Error(path, "is required")]
            return MISSING, []
        coerced, errors = self._coerce(value, path)
        if errors:
            return coerced, errors
        for validator in self.validators:
            message = validator(coerced)
            if message:
                errors.append(Error(path, message))
        return coerced, errors

    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        raise NotImplementedError


@dataclass
class StringField(Field):
    min_length: int | None = None
    max_length: int | None = None
    pattern: str | None = None
    choices: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        self._compiled = re.compile(self.pattern) if self.pattern else None

    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        if not isinstance(value, str):
            return value, [Error(path, f"must be a string, got {type(value).__name__}")]
        errors = []
        if self.min_length is not None and len(value) < self.min_length:
            errors.append(Error(path, f"must be at least {self.min_length} characters"))
        if self.max_length is not None and len(value) > self.max_length:
            errors.append(Error(path, f"must be at most {self.max_length} characters"))
        if self._compiled is not None and not self._compiled.search(value):
            errors.append(Error(path, f"does not match pattern {self.pattern!r}"))
        if self.choices is not None and value not in self.choices:
            errors.append(Error(path, f"must be one of {list(self.choices)}"))
        return value, errors


@dataclass
class IntField(Field):
    minimum: int | None = None
    maximum: int | None = None

    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        # bool is a subclass of int in Python - isinstance(True, int) is
        # True - so an int field must explicitly reject booleans, or
        # {"count": true} would silently "validate" as count=1.
        if isinstance(value, bool):
            return value, [Error(path, "must be an integer, got bool")]
        if isinstance(value, int):
            parsed = value
        elif isinstance(value, str):
            try:
                parsed = int(value)
            except ValueError:
                return value, [Error(path, f"cannot parse {value!r} as an integer")]
        else:
            return value, [Error(path, f"must be an integer, got {type(value).__name__}")]
        errors = []
        if self.minimum is not None and parsed < self.minimum:
            errors.append(Error(path, f"must be at least {self.minimum}"))
        if self.maximum is not None and parsed > self.maximum:
            errors.append(Error(path, f"must be at most {self.maximum}"))
        return parsed, errors


@dataclass
class FloatField(Field):
    minimum: float | None = None
    maximum: float | None = None

    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        if isinstance(value, bool):
            return value, [Error(path, "must be a number, got bool")]
        if isinstance(value, (int, float)):
            parsed = float(value)
        elif isinstance(value, str):
            try:
                parsed = float(value)
            except ValueError:
                return value, [Error(path, f"cannot parse {value!r} as a number")]
        else:
            return value, [Error(path, f"must be a number, got {type(value).__name__}")]
        errors = []
        if self.minimum is not None and parsed < self.minimum:
            errors.append(Error(path, f"must be at least {self.minimum}"))
        if self.maximum is not None and parsed > self.maximum:
            errors.append(Error(path, f"must be at most {self.maximum}"))
        return parsed, errors


@dataclass
class BoolField(Field):
    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        if isinstance(value, bool):
            return value, []
        if isinstance(value, str) and value.lower() in ("true", "false"):
            return value.lower() == "true", []
        return value, [Error(path, f"must be a boolean, got {type(value).__name__}")]


@dataclass
class ListField(Field):
    item: Field | None = None
    min_items: int | None = None
    max_items: int | None = None

    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        if not isinstance(value, list):
            return value, [Error(path, f"must be a list, got {type(value).__name__}")]
        errors = []
        if self.min_items is not None and len(value) < self.min_items:
            errors.append(Error(path, f"must have at least {self.min_items} items"))
        if self.max_items is not None and len(value) > self.max_items:
            errors.append(Error(path, f"must have at most {self.max_items} items"))
        if self.item is None:
            return value, errors
        result = []
        for index, item in enumerate(value):
            coerced, item_errors = self.item.validate(item, path + (index,))
            errors.extend(item_errors)
            result.append(coerced if not item_errors else item)
        return result, errors


@dataclass
class DictField(Field):
    """A nested object validated against another ``Schema`` - import is
    deferred to avoid a circular import, since ``Schema`` itself builds on
    ``Field``."""

    schema: Any = None  # a Schema instance

    def _coerce(self, value: Any, path: tuple) -> tuple[Any, list[Error]]:
        if not isinstance(value, dict):
            return value, [Error(path, f"must be an object, got {type(value).__name__}")]
        if self.schema is None:
            return value, []
        cleaned, errors = self.schema._validate_at(value, path)
        return cleaned, errors
