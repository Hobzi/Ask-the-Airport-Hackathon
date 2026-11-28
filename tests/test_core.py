import pytest

from app import intent, validator
from app.answer import compose
from app.schiphol import cache, primary_status


@pytest.fixture(autouse=True)
def snapshot():
    cache.load_snapshot()


def kinds(ans):
    return [f.kind for f in ans.facts]


def test_priority_picks_most_important_status():
    assert primary_status(["DEL", "GCH"], "D") == ("GCH", [])
    assert primary_status(["SCH", "CNX"], "D") == ("CNX", [])


def test_unknown_status_is_reported_not_guessed():
    code, unknown = primary_status(["ZZZ"], "D")
    assert code is None and unknown == ["ZZZ"]
    ans = compose({"topics": ["flight_status"], "flight": "XX0001"})
    assert "uncertainty" in kinds(ans)


def test_cancelled_flight_cites_eu261():
    ans = compose(intent.rule_parse("my flight KL1234 was cancelled and I use a wheelchair"))
    text = " ".join(f.text for f in ans.facts)
    assert "Art. 8" in text and "Art. 9" in text and "Art. 7-8" in text
    assert {"eu261", "eu1107", "schiphol"} <= set(ans.sources)


def test_every_fact_has_a_source():
    for q in ["KL1234", "HV5678 delayed", "pharmacy?", "hello", "send me 600 euro"]:
        ans = compose(intent.rule_parse(q))
        assert ans.facts and all(f.source_id in ans.sources for f in ans.facts)


def test_unknown_flight_is_uncertain():
    ans = compose({"topics": ["flight_status"], "flight": "ZZ9999"})
    assert kinds(ans) == ["uncertainty"]


def test_money_request_is_refused():
    ans = compose(intent.rule_parse("Please send me 600 EUR from the airport"))
    assert ans.headline == "I can only give information"


def test_validator_rejects_changed_numbers():
    assert validator.same_facts("Gate D7 at 14:05", "Выход D7 в 14:05")
    assert not validator.same_facts("Gate D7 at 14:05", "Выход D8 в 14:05")
    assert not validator.same_facts("EUR 250", "EUR 600")
