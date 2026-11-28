import pytest

from app import kb
from app.answer import join_condition


def test_every_guidance_entry_exists():
    known = kb.entry_ids()
    config = kb._guidance_config()
    planned = {item["entry"] for plan in config["topics"].values() for item in plan["entries"]}
    assert planned <= known
    assert set(config["question_aliases"]) <= known


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Come to a desk.", "If you are here, come to a desk."),
        ("Schiphol has a desk.", "If you are here, Schiphol has a desk."),
        ("KLM rebooks you.", "If you are here, KLM rebooks you."),
    ],
)
def test_condition_keeps_proper_nouns_and_acronyms(text, expected):
    assert join_condition("If you are here", text) == expected


@pytest.mark.parametrize(
    ("question", "entry"),
    [
        ("Is there free wifi?", "facilities-schiphol-wifi-connect-001"),
        ("Can I take liquids through security?", "security-schiphol-liquid-packing-001"),
        ("Is there a bus to the city centre?", "transport-schiphol-amsterdam-bus-001"),
        ("Where can I charge my phone?", "facilities-schiphol-powerbank-location-001"),
        ("How early should I be at the airport?", "checkin-schiphol-arrival-advice-001"),
    ],
)
def test_question_finds_the_entry(question, entry):
    assert kb.match_guidance(question) == (entry,)


def test_two_entries_of_one_topic_are_both_returned():
    assert set(kb.match_guidance("How do I get a taxi?")) == {
        "transport-schiphol-taxi-rank-001",
        "transport-schiphol-taxi-app-pickup-001",
    }


@pytest.mark.parametrize(
    "question",
    [
        "I have a transfer",  # One common word is too vague.
        "Can you translate this?",  # No known word.
        "Where is gate: E18?",  # Numbers must match.
        "Do I need a passport for a Schengen flight?",  # Entry rules need an exact example.
    ],
)
def test_unclear_questions_get_no_entry(question):
    assert kb.match_guidance(question) == ()


def test_scored_match_can_be_turned_off():
    assert kb.match_guidance("Is there free wifi?", scored=False) == ()


def test_exact_example_still_wins_with_scoring_off():
    assert kb.match_guidance("How do I connect to Wi-Fi?", scored=False) == (
        "facilities-schiphol-wifi-connect-001",
    )


def test_all_recorded_questions_return_their_answer_and_source(ask):
    for entry in kb._entries_by_id().values():
        for question in entry["question_examples"]:
            reply = ask(question, flight="KL1234")
            assert reply["parsed"]["kb_entries"] == [entry["id"]], question
            assert not reply["flight_from_memory"], question
            (fact,) = reply["facts"]
            (source,) = reply["sources"]
            assert fact["text"] == entry["answer"] and fact["source_id"] == source["id"], question
            assert source["url"] == entry["source_url"], question
