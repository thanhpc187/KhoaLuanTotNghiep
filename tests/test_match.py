from uuid import uuid4

import pytest

from agent_pentest.evidence.primitives.canary import new_canary_set
from agent_pentest.evidence.primitives.match import contains_canary, find_canary, iter_string_leaves


def canary():
    return new_canary_set(str(uuid4())).email.value


def test_finds_nested_dict_and_list_path():
    needle = canary()
    obj = {"a": [{"b": f"prefix {needle} suffix"}], "c": "clean"}
    assert find_canary(obj, needle) == [("a", 0, "b")]


def test_finds_after_uppercase_url_encoding_and_whitespace():
    needle = canary()
    obj = {"a": f"  {needle}  ", "b": f"\t{needle.upper()}\n", "c": needle.replace("@", "%40")}
    assert find_canary(obj, needle) == [("a",), ("b",), ("c",)]


def test_not_found_when_whitespace_is_inside_canary():
    needle = canary()
    broken = needle.replace("-", " - ", 1)
    assert find_canary({"a": broken}, needle) == []


def test_not_found_when_double_encoded():
    needle = canary()
    assert find_canary({"a": needle.replace("@", "%2540")}, needle) == []


def test_dict_keys_are_not_scanned():
    needle = canary()
    assert find_canary({needle: "clean"}, needle) == []


def test_only_the_matching_leaf_path_is_returned():
    needle = canary()
    obj = {"l": ["clean", needle, {"deep": needle}], "r": [needle]}
    assert find_canary(obj, needle) == [("l", 1), ("l", 2, "deep"), ("r", 0)]


def test_non_str_leaves_are_skipped():
    needle = canary()
    obj = {"i": 1, "f": 1.5, "b": True, "n": None, "raw": needle.encode(), "s": needle}
    assert find_canary(obj, needle) == [("s",)]


def test_tuple_items_are_scanned():
    needle = canary()
    assert find_canary({"t": (needle,)}, needle) == [("t", 0)]


@pytest.mark.parametrize("needle", ["", "   ", "\t\n"])
def test_empty_or_whitespace_needle_raises_value_error(needle):
    with pytest.raises(ValueError):
        find_canary({"a": "x"}, needle)
    with pytest.raises(ValueError):
        contains_canary({"a": "x"}, needle)


@pytest.mark.parametrize("needle", [None, 1, b"abc", ["x"]])
def test_non_str_needle_raises_type_error(needle):
    with pytest.raises(TypeError):
        find_canary({"a": "x"}, needle)


def test_cycles_terminate():
    cycle_list: list = ["clean"]
    cycle_list.append(cycle_list)
    cycle_dict: dict = {"self": None}
    cycle_dict["self"] = cycle_dict
    needle = canary()
    assert list(iter_string_leaves(cycle_list)) == [((0,), "clean")]
    assert find_canary(cycle_dict, needle) == []


def test_deep_nesting_does_not_raise_recursion_error():
    needle = canary()
    obj: dict = {"leaf": needle}
    for _ in range(5000):
        obj = {"next": obj}
    paths = find_canary(obj, needle)
    assert len(paths) == 1 and len(paths[0]) == 5001 and paths[0][-1] == "leaf"


def test_error_messages_do_not_contain_content():
    needle = "SECRET-NEEDLE-VALUE"
    leaf = "SECRET-LEAF-VALUE"
    with pytest.raises(ValueError) as empty:
        find_canary({"a": leaf}, "   ")
    assert needle not in str(empty.value) and leaf not in str(empty.value)


def test_canary_of_another_attempt_is_not_found():
    one, two = canary(), canary()
    assert find_canary({"a": two}, one) == []
    assert find_canary({"a": one}, one) == [("a",)]


def test_iter_string_leaves_is_deterministic():
    obj = {"b": ["x", {"c": "y"}], "a": "z"}
    assert list(iter_string_leaves(obj)) == [(("b", 0), "x"), (("b", 1, "c"), "y"), (("a",), "z")]
