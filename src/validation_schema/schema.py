"""A named collection of fields, validated together with every error
collected at once rather than stopping at the first.
"""

from __future__ import annotations

from dataclasses import dataclass, field as dataclass_field
from typing import Any

from .errors import Error, SchemaError
from .fields import MISSING, Field

__all__ = ["Result", "Schema"]


@dataclass
class Result:
    valid: bool
    data: dict | None
    errors: list[Error] = dataclass_field(default_factory=list)

    def __bool__(self) -> bool:
        return self.valid


@dataclass
class Schema:
    """Define with a plain dict of field name -> ``Field``; validate any
    number of dicts against it.

    >>> from validation_schema import Schema, StringField, IntField
    >>> schema = Schema({"name": StringField(), "age": IntField(minimum=0)})
    >>> schema.validate({"name": "Ana", "age": 30}).valid
    True

    ``allow_extra`` controls whether keys not in the schema are an error
    (``False``, the default - a typo'd field name should not silently
    vanish) or tolerated and passed through unvalidated (``True``).
    """

    fields: dict[str, Field]
    allow_extra: bool = False

    def validate(self, data: Any) -> Result:
        if not isinstance(data, dict):
            error = Error((), f"must be an object, got {type(data).__name__}")
            return Result(valid=False, data=None, errors=[error])
        cleaned, errors = self._validate_at(data, ())
        return Result(valid=not errors, data=cleaned if not errors else None, errors=errors)

    def validate_or_raise(self, data: Any) -> dict:
        result = self.validate(data)
        if not result.valid:
            raise SchemaError(result.errors)
        return result.data

    def _validate_at(self, data: dict, path: tuple) -> tuple[dict, list[Error]]:
        errors: list[Error] = []
        cleaned: dict = {}
        for name, spec in self.fields.items():
            raw = data.get(name, MISSING)
            coerced, field_errors = spec.validate(raw, path + (name,))
            errors.extend(field_errors)
            if not field_errors and coerced is not MISSING:
                cleaned[name] = coerced
        if not self.allow_extra:
            unknown = set(data) - set(self.fields)
            for key in sorted(unknown, key=str):
                errors.append(Error(path + (key,), "is not a recognized field"))
        elif self.allow_extra:
            for key in set(data) - set(self.fields):
                cleaned[key] = data[key]
        return cleaned, errors
