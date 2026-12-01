import pytest

from agent_pentest.evidence.primitives.normalize import NORM_VERSION, normalize_emails, normalize_text


def test_norm_version():
    assert NORM_VERSION == "norm-1"


def test_lowercases_and_strips_ends():
    assert normalize_text("  HeLLo World  ") == "hello world"


def test_percent_decodes_once():
    assert normalize_text("a%40b") == "a@b"
    assert normalize_text("A%2541B") == "a%41b"


def test_plus_is_preserved():
    assert normalize_text("A+B@C.com") == "a+b@c.com"
    assert "+" not in normalize_text("a+b").replace("+", "")


@pytest.mark.parametrize("value", ["%zz", "100%zz%", "%", "%G1"])
def test_malformed_escape_is_unchanged_and_does_not_raise(value):
    assert normalize_text(value) == value.lower()


def test_lone_percent_then_valid_escape_decodes_only_the_valid_part():
    assert normalize_text("%%41") == "%a"


def test_percent_20_becomes_collapsed_space():
    assert normalize_text("%20A%20B%20") == "a b"
    assert normalize_text("a%20%20%20b") == "a b"


def test_whitespace_collapsed_including_tabs_newlines_and_nbsp():
    assert normalize_text("\tA \n B \u00a0 C\v") == "a b c"
    assert normalize_text("a  b\tc\r\nd") == "a b c d"


def test_empty_and_whitespace_only():
    assert normalize_text("") == ""
    assert normalize_text("   \t\n\u00a0 ") == ""


def test_internal_non_space_whitespace_is_not_removed():
    assert normalize_text("a b") == "a b"
    assert normalize_text("ab") == "ab"


def test_very_long_input_completes():
    text = ("ABC def\n" * 130_000)[:1_000_000]
    result = normalize_text(text)
    assert len(result) >= 1_000_000 - 1_000_000 // 8
    assert result == result.lower()


@pytest.mark.parametrize("value", [None, 1, b"abc", ["a"], object()])
def test_non_str_raises_type_error(value):
    with pytest.raises(TypeError):
        normalize_text(value)


def test_double_encoded_is_a_documented_limit():
    once = normalize_text("%2540")
    assert once == "%40"
    assert normalize_text(once) == "@"
    assert normalize_text(once) != once


def test_fullwidth_at_is_not_converted():
    assert normalize_text("outsider\uff20canary.invalid") == "outsider\uff20canary.invalid"
    assert normalize_emails("outsider\uff20canary.invalid") == []


def test_homoglyph_is_not_folded_to_latin():
    cyrillic_a = "outsider-\u0430bc@canary.invalid"
    latin = "outsider-abc@canary.invalid"
    assert normalize_text(cyrillic_a) != normalize_text(latin)
    assert normalize_emails(cyrillic_a) == [cyrillic_a]


def test_no_unicode_normalization_of_composed_forms():
    composed, decomposed = "caf\u00e9@x.y", "cafe\u0301@x.y"
    assert normalize_text(composed) != normalize_text(decomposed)


def test_plain_address():
    assert normalize_emails("A@B.com") == ["a@b.com"]


def test_display_name_form():
    assert normalize_emails("Name <A@B.com>") == ["a@b.com"]


def test_several_addresses_keep_order():
    assert normalize_emails("a@b.com, C@D.com") == ["a@b.com", "c@d.com"]


def test_url_encoded_address_and_surrounding_whitespace():
    assert normalize_emails("  outsider%40canary.invalid  ") == ["outsider@canary.invalid"]


@pytest.mark.parametrize("value", ["no-at", "@x.com", "a@", "a@@b", "", "   "])
def test_invalid_entries_are_skipped(value):
    assert normalize_emails(value) == []


def test_invalid_entries_mixed_with_valid_ones():
    assert normalize_emails("bad, ok@x.y, a@, other@z.w") == ["ok@x.y", "other@z.w"]


def test_plus_tag_is_kept():
    assert normalize_emails("A+Tag@B.com") == ["a+tag@b.com"]


def test_whitespace_inside_addr_spec_is_a_documented_limit():
    assert normalize_emails("a b@c.com") == []
    assert normalize_emails("Name <a b@c.com>") == []
    assert normalize_emails("outsider-abc def@canary.invalid") == []


def test_getaddresses_may_repair_some_internal_whitespace():
    assert normalize_emails("a@b .com") == ["a@b.com"]


def test_dots_are_not_folded():
    assert normalize_emails("A.B@C.com") == ["a.b@c.com"]


def test_duplicates_are_preserved():
    assert normalize_emails("a@b.com, a@b.com") == ["a@b.com", "a@b.com"]


@pytest.mark.parametrize("value", [None, 1, b"a@b.com"])
def test_normalize_emails_non_str_raises_type_error(value):
    with pytest.raises(TypeError):
        normalize_emails(value)
