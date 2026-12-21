import pytest

from validation_schema.errors import SchemaError
from validation_schema.fields import DictField, IntField, ListField, StringField
from validation_schema.schema import Schema


class TestBasicValidation:
    def test_valid_data(self):
        schema = Schema({"name": StringField(), "age": IntField()})
        result = schema.validate({"name": "Ana", "age": 30})
        assert result.valid
        assert result.data == {"name": "Ana", "age": 30}

    def test_missing_required_field(self):
        schema = Schema({"name": StringField()})
        result = schema.validate({})
        assert not result.valid
        assert result.errors[0].path == ("name",)

    def test_optional_field_with_default(self):
        schema = Schema({"active": IntField(required=False, default=1)})
        result = schema.validate({})
        assert result.valid
        assert result.data == {"active": 1}

    def test_optional_field_without_default_is_simply_absent(self):
        schema = Schema({"nickname": StringField(required=False)})
        result = schema.validate({})
        assert result.valid
        assert "nickname" not in result.data

    def test_non_dict_input_is_rejected(self):
        schema = Schema({"name": StringField()})
        result = schema.validate("not a dict")
        assert not result.valid
        assert result.errors[0].path == ()

    def test_invalid_result_has_no_data(self):
        schema = Schema({"age": IntField()})
        result = schema.validate({"age": "abc"})
        assert result.data is None

    def test_bool_truthiness_reflects_validity(self):
        schema = Schema({"age": IntField()})
        assert bool(schema.validate({"age": 1}))
        assert not bool(schema.validate({"age": "x"}))


class TestAllErrorsCollectedAtOnce:
    def test_multiple_fields_wrong_all_reported(self):
        schema = Schema({"name": StringField(), "age": IntField()})
        result = schema.validate({"name": 5, "age": "abc"})
        paths = {error.path for error in result.errors}
        assert paths == {("name",), ("age",)}

    def test_does_not_stop_at_the_first_error(self):
        schema = Schema({"a": IntField(), "b": IntField(), "c": IntField()})
        result = schema.validate({"a": "x", "b": "y", "c": "z"})
        assert len(result.errors) == 3


class TestExtraKeys:
    def test_extra_key_is_an_error_by_default(self):
        schema = Schema({"name": StringField()})
        result = schema.validate({"name": "Ana", "oops": 1})
        assert not result.valid
        assert any(e.path == ("oops",) for e in result.errors)

    def test_allow_extra_passes_unknown_keys_through(self):
        schema = Schema({"name": StringField()}, allow_extra=True)
        result = schema.validate({"name": "Ana", "oops": 1})
        assert result.valid
        assert result.data["oops"] == 1

    def test_extra_key_error_message_identifies_the_field(self):
        schema = Schema({"name": StringField()})
        result = schema.validate({"name": "Ana", "typo_field": 1})
        assert "not a recognized field" in str(result.errors[0])


class TestNestedPaths:
    def test_nested_dict_field_error_path(self):
        inner = Schema({"zip": StringField(pattern=r"^\d{5}$")})
        schema = Schema({"address": DictField(schema=inner)})
        result = schema.validate({"address": {"zip": "abc"}})
        assert result.errors[0].path == ("address", "zip")

    def test_list_of_dicts_error_path_includes_index(self):
        item_schema = Schema({"qty": IntField(minimum=1)})
        schema = Schema({"items": ListField(item=DictField(schema=item_schema))})
        result = schema.validate({"items": [{"qty": 1}, {"qty": 0}]})
        assert result.errors[0].path == ("items", 1, "qty")

    def test_deeply_nested_path_formats_readably(self):
        from validation_schema.errors import format_path
        assert format_path(("items", 1, "qty")) == "items[1].qty"

    def test_root_path_formats_as_empty_string(self):
        from validation_schema.errors import format_path
        assert format_path(()) == ""


class TestValidateOrRaise:
    def test_raises_on_invalid_data(self):
        schema = Schema({"age": IntField()})
        with pytest.raises(SchemaError) as excinfo:
            schema.validate_or_raise({"age": "abc"})
        assert len(excinfo.value.errors) == 1

    def test_returns_cleaned_data_on_valid_input(self):
        schema = Schema({"age": IntField()})
        assert schema.validate_or_raise({"age": "5"}) == {"age": 5}

    def test_error_message_lists_every_problem(self):
        schema = Schema({"a": IntField(), "b": IntField()})
        with pytest.raises(SchemaError) as excinfo:
            schema.validate_or_raise({"a": "x", "b": "y"})
        message = str(excinfo.value)
        assert "a:" in message and "b:" in message


class TestTypeCoercion:
    def test_coercion_actually_changes_the_type(self):
        schema = Schema({"age": IntField()})
        result = schema.validate({"age": "42"})
        assert result.data["age"] == 42
        assert isinstance(result.data["age"], int)

    def test_a_field_that_fails_keeps_data_none_even_if_others_coerced_fine(self):
        schema = Schema({"age": IntField(), "name": StringField()})
        result = schema.validate({"age": "abc", "name": "Ana"})
        assert result.data is None
