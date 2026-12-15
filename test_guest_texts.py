from hypothesis import given, strategies as st
from guest_texts import TEXTS , choose_language
from main import junk_handler

@given(lang=st.one_of(st.none(), st.text()), reason=st.sampled_from(list(TEXTS)))
def test_always_return_known_text(lang , reason):
    msg = {"message": {"from": {"language_code": lang}}}
    result = choose_language(msg, reason)
    assert result in TEXTS[reason].values()

@given(msg=st.text(alphabet=st.characters(categories=["P", "S", "Z"]), min_size=1))
def test_no_letters_is_ignored(msg):
    assert junk_handler(msg) == {"ignored": True}

@given(msg=st.text(alphabet=st.characters(categories=["P", "S"]), min_size=41))
def test_long_symbols_without_spaces_is_ignored(msg):
    assert junk_handler(msg) == {"ignored": True}