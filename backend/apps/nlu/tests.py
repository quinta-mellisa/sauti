import itertools

from apps.nlu.service import resolve_reply_language, should_ask_language, validate


def test_validate_forces_catalog_and_module():
    got = validate({"module": "HR", "intent": "customer_balance", "entities": {"customer": "Twiga", "evil": "x"},
                    "language": "klingon", "confidence": 7})
    assert got["module"] == "FINANCE" and got["entities"] == {"customer": "Twiga"}
    assert got["language"] == "en" and got["confidence"] == 1.0


def test_unknown_intent_needs_clarification():
    assert validate({"intent": "drop_database"})["needs_clarification"] is True


def test_set_reply_language_entity_normalised():
    assert validate({"intent": "set_reply_language", "entities": {"language": "sw"}})["entities"] == {"language": "SW"}


# Reply language for every combination: input sw/en/mixed x preference AUTO/SW/EN
EXPECTED = {
    ("sw", "AUTO"): "sw", ("sw", "SW"): "sw", ("sw", "EN"): "en",
    ("en", "AUTO"): "en", ("en", "SW"): "sw", ("en", "EN"): "en",
    ("mixed", "AUTO"): "sw", ("mixed", "SW"): "sw", ("mixed", "EN"): "en",
}


def test_reply_language_matrix():
    for lang, pref in itertools.product(("sw", "en", "mixed"), ("AUTO", "SW", "EN")):
        assert resolve_reply_language(pref, lang) == EXPECTED[(lang, pref)], (lang, pref)


def test_ask_once_only_for_sw_or_mixed_without_preference():
    assert should_ask_language(False, "sw") and should_ask_language(False, "mixed")
    assert not should_ask_language(False, "en") and not should_ask_language(True, "sw")
