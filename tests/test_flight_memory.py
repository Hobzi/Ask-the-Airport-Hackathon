"""The browser remembers the flight; the server decides on its use."""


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


def test_english_let_is_not_the_slovak_word_for_flight(ask):
    result = ask("Please let me know if there is a pharmacy", flight="KL1234")
    assert result["flight_from_memory"] is False
    assert any(fact["source_id"] == "svc-pharmacy" for fact in result["facts"])


def test_words_after_flight_do_not_replace_the_remembered_flight(ask):
    result = ask("My flight is 2 hours late", flight="KL1234")
    assert result["flight"] == "KL1234" and result["flight_from_memory"] is True


def test_unrecognised_question_does_not_get_a_flight_answer(ask):
    result = ask("Can I bring my laptop in hand luggage?", flight="KL1234")
    assert result["flight_from_memory"] is False and result["headline"] == "How can I help?"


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
