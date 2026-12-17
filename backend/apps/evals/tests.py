"""NLU regression on the eval sets (offline): dataset integrity + the harness scoring. Live model runs: eval_models."""
import pytest
from django.core.management import call_command

from apps.evals.datasets.cases import SETS, all_cases
from apps.evals.management.commands.eval_models import entities_match, pick_cases
from apps.nlu.catalog import CATALOG
from apps.nlu.service import resolve_reply_language, understand


def test_each_set_has_at_least_30_cases_and_covers_every_module():
    for name, cases in SETS.items():
        assert len(cases) >= 30, name
        assert {CATALOG[i][0] for _t, i, _e in cases} >= {"FINANCE", "PROCUREMENT", "HR", "NONE"}, name


def test_labels_are_valid_and_entities_allowed():
    for c in all_cases():
        module, _tool, allowed = CATALOG[c["intent"]]
        assert set(c["entities"]) <= set(allowed), c
        assert c["lang"] in ("sw", "en", "mixed")


def test_every_intent_is_exercised_in_every_set():
    for name, cases in SETS.items():
        assert {i for _t, i, _e in cases} >= {k for k in CATALOG if k != "unknown"}, name


class GoldProvider:
    """A 'perfect model': looks the text up in the dataset and answers with the label."""

    def __init__(self):
        self.gold = {c["text"]: c for c in all_cases()}

    def chat_json(self, messages, schema, role=None, model=None):
        c = self.gold[messages[-1]["content"]]
        return {"module": c["module"], "intent": c["intent"], "entities": c["entities"], "language": c["lang"],
                "normalized_english": c["text"], "confidence": 1}, 0.01


def test_perfect_model_scores_100_percent_on_every_case():
    ai = GoldProvider()
    for c in all_cases():
        got, _ = understand(c["text"], ai)
        assert got["intent"] == c["intent"] and got["module"] == c["module"] and entities_match(c["entities"], got["entities"])


def test_reply_language_for_every_eval_case_and_preference():
    for c in all_cases():
        for pref in ("AUTO", "SW", "EN"):
            expected = {"SW": "sw", "EN": "en"}.get(pref) or ("en" if c["lang"] == "en" else "sw")
            assert resolve_reply_language(pref, c["lang"]) == expected


def test_pick_cases_limit_takes_each_set():
    assert {c["set"] for c in pick_cases(2, list(SETS))} == set(SETS) and len(pick_cases(2, list(SETS))) == 8


def test_entities_match_rules():
    assert entities_match({"days": 30}, {"days": "30"}) and entities_match({"customer": "Twiga"}, {"customer": " twiga "})
    assert not entities_match({"days": 30}, {})
