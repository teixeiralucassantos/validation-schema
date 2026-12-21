# validation-schema

Declarative validation for nested data: typed fields with coercion,
custom rules, and every error collected at once with its full path
(`items[1].qty`, not just "something is wrong").

## Problem

Validating nested dicts/lists by hand tends to either stop at the first
problem (useless for an API that should tell a client everything wrong
with its request in one response) or report errors with no location
("qty must be at least 1" - which item? there are twelve). And Python has
a specific, easy-to-miss trap for a typed "integer" field: `bool` is a
subclass of `int`, so `isinstance(True, int)` is `True` - a naive int
field accepts `{"count": true}` as `count = 1` without ever noticing it
wasn't a number.

## Decisions worth knowing

- **Every error is collected, never fail-fast.** `Schema.validate()`
  walks the entire structure and returns every problem found, each with
  the exact path to where it is (`"items[1].qty"`), so a caller can show
  a user (or a client of an API) the whole list in one round trip instead
  of one error per request.
- **`bool` is explicitly rejected by `IntField` and `FloatField`**, even
  though Python's own `isinstance` would let it through - this is checked
  before the general type check specifically so the error message says
  "got bool", not a value that silently became `1`.
- **"Missing" and "present but `None`" are different things**, tracked
  with a dedicated sentinel rather than conflating them with Python's own
  `None`. A field with `default=None` and one that is simply absent both
  need to resolve correctly, and `None` is a value someone might
  legitimately send.
- **Unknown keys are an error by default** (`allow_extra=False`) - a
  typo'd field name (`"neme"` instead of `"name"`) silently vanishing
  into nowhere is a worse failure mode than being told about it.
- **Coercion only applies when there are no errors for that field.** A
  field that failed validation keeps its original raw value in the error
  path's context rather than a partially-coerced one, and the whole
  result's `data` is `None` whenever anything failed - "mostly valid with
  a few things to fix" is not a state this returns as usable data.

## Usage

```python
from validation_schema import Schema, StringField, IntField, ListField, DictField

item_schema = Schema({"sku": StringField(), "qty": IntField(minimum=1)})
order_schema = Schema({
    "order_id": StringField(pattern=r"^ORD-\d+$"),
    "items": ListField(item=DictField(schema=item_schema), min_items=1),
})

result = order_schema.validate(payload)
if not result.valid:
    for error in result.errors:
        print(error)   # "items[1].qty: must be at least 1"
else:
    use(result.data)   # coerced: strings parsed to int/float where typed so
```

## Tests

`pytest` (53 tests) plus an end-to-end demo validating a realistic
order-API payload with nested addresses and a list of line items.

- **A real bug, found by the very first manual check before any test
  existed**: `fields.py` and `schema.py` each defined their own
  module-level `_MISSING` sentinel object - two different objects, both
  named the same thing. `Schema._validate_at` looked a key up with
  *its own* `_MISSING` as the default, then passed that through to
  `Field.validate`, which checked `value is _MISSING` against *its own*,
  different, sentinel. The identity check was always false, so a missing
  optional field's `default` was never applied and its `required` check
  never fired - instead the absent value fell straight through to
  `_coerce()`, which then reported every unfilled optional field as a
  type error. A schema with any `default=...` or `required=False` field
  was broken for every input, including otherwise-perfectly-valid ones.
  Fixed by defining one `MISSING` sentinel in `fields.py` and importing
  it into `schema.py` instead of each module rolling its own.
- `test_bool_is_rejected_even_though_it_is_an_int_subclass` (and the
  equivalent for `FloatField`) confirm the explicit `isinstance(value,
  bool)` check actually fires before the general `isinstance(value, int)`
  check that would otherwise let it through.

## Known limitations

- No union/`oneOf` field type - a value cannot be validated against
  "either schema A or schema B".
- No cross-field validation (e.g. "end_date must be after start_date")
  built in; the `validators` list on a `Field` only sees that one field's
  own coerced value, not its siblings.
- String pattern matching uses `re.search`, not `re.fullmatch` wrapped
  implicitly - a caller who wants to anchor a pattern to the whole string
  needs to write `^...$` themselves (as every example here does).
