"""The browser remembers the flight; the server decides on its use."""

import pytest

from app import llm
from app.schiphol import cache


def test_flight_from_question_is_returned_for_the_browser_to_remember(ask):
    result = ask("What is the status of KL1234?")
    assert result["flight"] == "KL1234" and result["flight_from_memory"] is False


def test_follow_up_question_uses_remembered_flight(ask):
    result = ask("Where do I go?", flight="KL1234")
    assert result["flight"] == "KL1234" and result["flight_from_memory"] is True
    assert "KL1234" in result["headline"]


def test_follow_up_in_russian_uses_remembered_flight(ask):
    result = ask("Куда мне идти?", flight="HV5678")
    assert result["flight_from_memory"] is True and "HV5678" in result["headline"]


def test_unrelated_question_does_not_drag_the_flight_in(ask):
    result = ask("Is there a pharmacy?", flight="KL1234")
    assert result["flight"] is None and "KL1234" not in result["headline"]


@pytest.mark.parametrize("question", ["Where do I go?", "What's my gate?", "Is it delayed?"])
def test_other_follow_up_questions_use_remembered_flight(ask, question):
    result = ask(question, flight="KL1234")
    assert result["flight"] == "KL1234" and result["flight_from_memory"] is True
    assert "KL1234" in result["headline"]


def test_english_let_is_not_the_slovak_word_for_flight(ask):
    result = ask("Please let me know if there is a pharmacy", flight="KL1234")
    assert result["flight_from_memory"] is False
    assert any(fact["source_id"] == "svc-pharmacy" for fact in result["facts"])


def test_words_after_flight_do_not_replace_the_remembered_flight(ask):
    result = ask("My flight is 2 hours late", flight="KL1234")
    assert result["flight"] == "KL1234" and result["flight_from_memory"] is True


def test_perun_can_find_the_pharmacy_topic_with_a_remembered_flight(monkeypatch, ask):
    async def classify(system, question):
        if system.startswith("Translate the passenger question"):
            return {"question": question}
        return {"topics": ["pharmacy"]}

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "chat_json", classify)

    result = ask("Where can I get something for a headache?", flight="5F5738")
    assert result["parsed"] == {"flight": None, "topics": ["pharmacy"]}
    assert any(fact["source_id"] == "svc-pharmacy" for fact in result["facts"])


@pytest.mark.parametrize(
    ("question", "remembered_flight", "classified_topic"),
    [
        ("Где я могу заночевать?", "5F5738", None),
        ("Где я могу заночевать?", "5F5738", "unknown"),
        ("Где я могу заночевать?", "5F5738", "flight_status"),
        ("Can I sleep in the terminal?", "KL1234", "flight_status"),
    ],
)
def test_unsupported_question_reports_missing_information_without_looking_up_the_flight(
    monkeypatch, ask, question, remembered_flight, classified_topic
):
    async def classify(system, question):
        if system.startswith("Translate the passenger question"):
            return {"question": "Where can I sleep overnight?"}
        return {"topics": [classified_topic]}

    async def unexpected_lookup(flight):
        pytest.fail(f"Looked up unrelated flight {flight}")

    monkeypatch.setattr(llm, "enabled", lambda: classified_topic is not None)
    monkeypatch.setattr(llm, "chat_json", classify)
    monkeypatch.setattr(cache, "ensure", unexpected_lookup)

    result = ask(question, flight=remembered_flight)
    assert result["parsed"]["flight"] is None
    assert result["flight"] is None and not result["flight_from_memory"]
    assert result["headline"] == "I don’t have verified information to answer that"
    (fact,) = result["facts"]
    assert fact["kind"] == "uncertainty"
    assert {source["id"] for source in result["sources"]} == {"airport"}


def test_new_flight_in_question_replaces_remembered_one(ask):
    result = ask("And what about HV5678?", flight="KL1234")
    assert result["flight"] == "HV5678" and result["flight_from_memory"] is False


def test_unknown_flight_is_not_remembered(ask):
    assert ask("ZZ9999")["flight"] is None


def test_garbage_in_flight_field_is_ignored(ask):
    result = ask("Where do I go?", flight="<script>")
    assert result["flight"] is None and result["flight_from_memory"] is False


def test_money_request_never_uses_the_flight(ask):
    result = ask("send me 600 EUR", flight="KL1234")
    assert result["headline"] == "I can only give information" and result["flight"] is None
