from validation_schema.fields import (
    BoolField, DictField, FloatField, IntField, ListField, StringField,
)
from validation_schema.schema import Schema


class TestStringField:
    def test_valid_string(self):
        value, errors = StringField()._coerce("hi", ())
        assert value == "hi" and errors == []

    def test_wrong_type(self):
        _, errors = StringField()._coerce(5, ())
        assert len(errors) == 1

    def test_min_length(self):
        _, errors = StringField(min_length=3)._coerce("ab", ())
        assert errors

    def test_max_length(self):
        _, errors = StringField(max_length=2)._coerce("abc", ())
        assert errors

    def test_pattern(self):
        _, errors = StringField(pattern=r"^\d+$")._coerce("abc", ())
        assert errors
        _, ok_errors = StringField(pattern=r"^\d+$")._coerce("123", ())
        assert ok_errors == []

    def test_choices(self):
        _, errors = StringField(choices=("a", "b"))._coerce("c", ())
        assert errors


class TestIntField:
    def test_valid_int(self):
        value, errors = IntField()._coerce(5, ())
        assert value == 5 and errors == []

    def test_parses_numeric_string(self):
        value, errors = IntField()._coerce("5", ())
        assert value == 5 and errors == []

    def test_rejects_non_numeric_string(self):
        _, errors = IntField()._coerce("abc", ())
        assert errors

    def test_rejects_float_string(self):
        """int('5.5') raises, which is the correct behavior here - a
        float-looking string should not silently become an int."""
        _, errors = IntField()._coerce("5.5", ())
        assert errors

    def test_bool_is_rejected_even_though_it_is_an_int_subclass(self):
        """isinstance(True, int) is True in Python - this must not let a
        boolean silently pass as a valid integer."""
        _, errors = IntField()._coerce(True, ())
        assert errors
        _, errors_false = IntField()._coerce(False, ())
        assert errors_false

    def test_minimum(self):
        _, errors = IntField(minimum=0)._coerce(-1, ())
        assert errors

    def test_maximum(self):
        _, errors = IntField(maximum=10)._coerce(11, ())
        assert errors

    def test_wrong_type(self):
        _, errors = IntField()._coerce([], ())
        assert errors


class TestFloatField:
    def test_valid_float(self):
        value, errors = FloatField()._coerce(1.5, ())
        assert value == 1.5 and errors == []

    def test_int_is_coerced_to_float(self):
        value, errors = FloatField()._coerce(5, ())
        assert value == 5.0 and isinstance(value, float)

    def test_parses_numeric_string(self):
        value, errors = FloatField()._coerce("1.5", ())
        assert value == 1.5

    def test_bool_is_rejected(self):
        _, errors = FloatField()._coerce(True, ())
        assert errors

    def test_minimum_and_maximum(self):
        _, low = FloatField(minimum=0.0)._coerce(-0.1, ())
        _, high = FloatField(maximum=1.0)._coerce(1.1, ())
        assert low and high


class TestBoolField:
    def test_true_and_false(self):
        assert BoolField()._coerce(True, ()) == (True, [])
        assert BoolField()._coerce(False, ()) == (False, [])

    def test_string_true_false(self):
        assert BoolField()._coerce("true", ()) == (True, [])
        assert BoolField()._coerce("False", ()) == (False, [])

    def test_other_string_is_rejected(self):
        _, errors = BoolField()._coerce("yes", ())
        assert errors

    def test_int_is_rejected(self):
        _, errors = BoolField()._coerce(1, ())
        assert errors


class TestListField:
    def test_valid_list_of_strings(self):
        field = ListField(item=StringField())
        value, errors = field._coerce(["a", "b"], ())
        assert value == ["a", "b"] and errors == []

    def test_wrong_type(self):
        field = ListField(item=StringField())
        _, errors = field._coerce("not a list", ())
        assert errors

    def test_item_errors_carry_the_index_in_the_path(self):
        field = ListField(item=StringField())
        _, errors = field._coerce(["a", 5], ())
        assert len(errors) == 1
        assert errors[0].path == (1,)

    def test_min_items(self):
        field = ListField(item=StringField(), min_items=2)
        _, errors = field._coerce(["a"], ())
        assert errors

    def test_max_items(self):
        field = ListField(item=StringField(), max_items=1)
        _, errors = field._coerce(["a", "b"], ())
        assert errors

    def test_no_item_field_means_no_per_item_validation(self):
        field = ListField()
        value, errors = field._coerce([1, "a", None], ())
        assert value == [1, "a", None] and errors == []


class TestDictField:
    def test_valid_nested_object(self):
        inner = Schema({"x": IntField()})
        field = DictField(schema=inner)
        value, errors = field._coerce({"x": 1}, ())
        assert value == {"x": 1} and errors == []

    def test_wrong_type(self):
        field = DictField(schema=Schema({}))
        _, errors = field._coerce("nope", ())
        assert errors

    def test_nested_errors_carry_the_full_path(self):
        inner = Schema({"x": IntField(minimum=0)})
        field = DictField(schema=inner)
        _, errors = field._coerce({"x": -1}, ("address",))
        assert errors[0].path == ("address", "x")
