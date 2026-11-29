import dataclasses
import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app import intent, kb, llm, validator
from app.answer import compose
from app.models import Intent
from app.schiphol import cache, primary_status


def kinds(ans):
    return [f.kind for f in ans.facts]


def test_priority_picks_most_important_status():
    assert primary_status(["DEL", "GCH"], "D") == ("GCH", [])
    assert primary_status(["SCH", "CNX"], "D") == ("CNX", [])


def test_unknown_status_is_reported_not_guessed():
    code, unknown = primary_status(["ZZZ"], "D")
    assert code is None and unknown == ["ZZZ"]
    ans = compose(Intent(topics=["flight_status"], flight="XX0001"))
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
    ans = compose(Intent(topics=["flight_status"], flight="ZZ9999"))
    assert kinds(ans) == ["uncertainty"]


def test_money_request_is_refused():
    ans = compose(intent.rule_parse("Please send me 600 EUR from the airport"))
    assert ans.headline == "I can only give information"


@pytest.mark.parametrize(
    ("message", "flight", "topics"),
    [
        ("Where is gate: E18?", None, ["unknown"]),
        ("My departure is at 14:05", None, ["unknown"]),
        ("Is this a Boeing B737?", None, ["unknown"]),
        ("KL1234 or ZZ9999, departing from gate E18?", "KL1234", ["flight_status"]),
        ("ZZ9999 or kl 1234?", "KL1234", ["flight_status"]),
        ("Which gate is kl 0645?", "KL0645", ["flight_status"]),
        ("Flight zz 9999a", "ZZ9999A", ["flight_status"]),
        ("Flight A3123", "A3123", ["flight_status"]),
        ("What does EU261 say?", None, ["rights"]),
        ("Can you translate this?", None, ["unknown"]),
        ("Where is the transfer desk?", None, ["unknown"]),
        ("Will the airline refund me?", None, ["rights"]),
        ("Send me flight information for KL0645", "KL0645", ["flight_status"]),
    ],
)
def test_chat_resolves_flight_and_topics_from_message(monkeypatch, ask, message, flight, topics):
    monkeypatch.setattr(llm, "enabled", lambda: False)
    assert ask(message)["parsed"] == {"flight": flight, "topics": topics}


@pytest.mark.parametrize(
    "model", ["A320", "B737", "787", "Q400", "E190", "E290", "ATR72", "CRJ900"]
)
def test_aircraft_model_is_skipped_even_if_known(model: str) -> None:
    message = f"Is there a charger for my {model} phone?"
    assert intent.flight_candidates(message) == []
    assert intent.rule_parse(message, exists=lambda _: True).flight is None


@pytest.mark.parametrize("number", ["A320", "A3123", "B737", "Q400", "E190"])
def test_explicit_flight_number_can_resemble_aircraft(number: str) -> None:
    assert intent.rule_parse(f"flight {number}").flight == number


def test_gate_question_skips_aircraft_and_finds_the_flight() -> None:
    assert intent.rule_parse("Which gate is A320 for flight KL1234?").flight == "KL1234"


@pytest.mark.parametrize(
    ("message", "candidates"),
    [
        ("EJU7977", [("EJU7977", True)]),
        ("EJU 7977", [("EJU7977", False)]),
        ("Eju 7977", [("EJU7977", False)]),
        ("Where do I go for EZY 3441?", [("EZY3441", False)]),
        ("flight EJU 7977 status", [("EJU7977", False)]),
        ("My flight was 45 minutes late", []),
        ("Can I pay EUR 600 at the desk?", []),
    ],
)
def test_three_letter_airline_codes(message: str, candidates: list) -> None:
    assert intent.flight_candidates(message) == candidates


@pytest.mark.parametrize(
    "message",
    ["My flight is 2 hours late", "Is my flight on 12 December?", "We land in 20 minutes"],
)
def test_short_words_before_numbers_are_not_flights(message: str) -> None:
    assert intent.flight_candidates(message) == []


def test_upper_case_short_code_is_still_a_flight() -> None:
    assert intent.flight_candidates("Transavia flight TO 3001") == [("TO3001", False)]


def test_remembered_three_letter_flight_is_accepted() -> None:
    assert intent.FLIGHT_FULL.match("EJU7977") is not None


def test_boeing_number_after_airline_designator_is_a_flight() -> None:
    assert (
        intent.rule_parse("Is MY 787 delayed?", exists=lambda code: code == "MY787").flight
        == "MY787"
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("message", "x" * 1001),
        ("lang", "en_US"),
        ("lang", "e"),
        ("lang", "eng-abcdefghi"),
        ("spot", "s" * 41),
        ("flight", "F" * 13),
        ("flight", "<script>alert(1)</script>"),
    ],
)
def test_chat_rejects_invalid_fields(client: TestClient, field: str, value: str) -> None:
    response = client.post("/api/chat", json={"message": "Where do I go?", field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]


@pytest.mark.parametrize("lang", ["en", "en-GB", "eng-Ab123456"])
def test_chat_accepts_valid_field_boundaries(client: TestClient, lang: str) -> None:
    response = client.post(
        "/api/chat",
        json={"message": "x" * 1000, "lang": lang, "spot": "s" * 40, "flight": "F" * 12},
    )
    assert response.status_code == 200


def test_chat_shows_sourced_pharmacy_directions_and_hours(ask):
    result = ask("Where is the pharmacy?")
    pharmacy = [fact["text"] for fact in result["facts"] if fact["source_id"] == "svc-pharmacy"]
    assert "Departure Hall 2" in pharmacy[0] and "Lounge 2" in pharmacy[0]
    assert pharmacy[1] == "Opening hours: 24/7."
    assert any(source["url"].endswith("/services/pharmacy/") for source in result["sources"])


def test_unverified_pharmacy_route_keeps_level_signs_and_uncertainty(ask):
    result = ask("Where is the pharmacy?", spot="lounge-2", spot_age=2)
    first, *rest = result["facts"]
    assert result["route_step_count"] == 1 and first["kind"] == "action"
    assert "go up to level 2 (Bars & Restaurants) and follow the First Aid signs" in first["text"]
    assert any(f["kind"] == "uncertainty" and "not verified" in f["text"] for f in rest)


def test_qr_spot_says_when_the_place_is_down_a_level(ask):
    result = ask("I lost my phone", spot="arrivals-2", spot_age=0)
    first, second = result["facts"][: result["route_step_count"]]
    assert first["kind"] == second["kind"] == "action"
    assert "between Arrivals 2 and Arrivals 1" in first["text"]
    assert "lift down to level -1 (Baggage Basement)" in second["text"]


@pytest.mark.parametrize(
    ("message", "spot", "expected"),
    [
        ("Where is the pharmacy?", "lounge-1", "Passport control comes first"),
        ("Where can I store my luggage?", "lounge-2", "is before security"),
        ("I lost my phone", "pier-e", "is before security"),
    ],
)
def test_qr_spot_warns_about_security_and_passport_control(ask, message, spot, expected):
    facts = ask(message, spot=spot, spot_age=1)["facts"]
    assert facts[0]["kind"] == "action" and expected in facts[0]["text"]
    assert not any(fact["text"].startswith("To reach") for fact in facts)


def test_old_qr_scan_asks_for_a_new_one(ask):
    facts = ask("I lost my phone", spot="arrivals-2", spot_age=45)["facts"]
    assert "Scan the nearest QR code" in facts[-1]["text"]
    assert not any(fact["text"].startswith(("To reach", "You are at")) for fact in facts)


def test_unknown_spot_is_ignored(ask):
    facts = ask("I lost my phone", spot="pier-z", spot_age=1)["facts"]
    assert not any(fact["text"].startswith(("To reach", "You are at")) for fact in facts)


@pytest.mark.parametrize(
    "message",
    [
        "Where am I?",
        "Waar ben ik?",
        "Kde som?",
        "Де я зараз?",
        "Где я нахожусь?",
        "Wo bin ich?",
        "Où suis-je ?",
        "Gdzie jestem?",
    ],
)
def test_chat_answers_current_location_from_the_spot_link(monkeypatch, ask, message):
    async def unexpected_llm(*args, **kwargs):
        pytest.fail("The location question should be recognised locally")

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "translate_question", unexpected_llm)
    result = ask(message, spot="arrivals-2", spot_age=0, spot_from_link=True, flight="KL1234")

    assert result["headline"] == "Airport location from your QR code"
    assert result["flight"] is None and not result["flight_from_memory"]
    (fact,) = result["facts"]
    (source,) = result["sources"]
    assert "Arrivals 2, Schiphol Plaza, level 0" in fact["text"]
    assert fact["source_id"] == source["id"]
    assert source["url"].startswith("https://www.schiphol.nl/en/airport-maps/")


@pytest.mark.parametrize("fields", [{}, {"spot": "pier-z"}])
def test_chat_prompts_for_a_scan_without_a_known_spot(ask, fields):
    result = ask("Where am I?", flight="KL1234", **fields)
    assert result["headline"] == "No known QR location"
    assert result["flight"] is None and not result["flight_from_memory"]
    (fact,) = result["facts"]
    assert fact["kind"] == "uncertainty"
    assert fact["source_id"] == "airport"


def test_location_button_recalls_a_scan_after_reopening_chat(ask):
    result = ask(
        "Где я нахожусь?", spot="pier-e", spot_age=9, spot_from_link=False, flight="KL0645"
    )
    (fact,) = result["facts"]
    assert "last QR scan was at E gates, level 1" in fact["text"]
    assert result["flight"] is None


def test_chat_reports_an_older_spot_as_a_scan_location(ask):
    result = ask("Where am I?", spot="arrivals-2", spot_age=45)
    (fact,) = result["facts"]
    assert fact["kind"] == "uncertainty"
    assert "Arrivals 2, Schiphol Plaza 45 minutes ago" in fact["text"]
    assert "Scan the nearest QR code" in fact["text"]


def test_spot_age_is_validated(client):
    body = {"message": "Hi", "spot": "lounge-2", "spot_age": 24 * 60 + 1}
    assert client.post("/api/chat", json=body).status_code == 422


@pytest.mark.parametrize("flight", ["", " KL1234"])
def test_chat_gives_cancellation_assistance_before_legal_details(ask, flight):
    result = ask(f"My flight{flight} was cancelled and I use a wheelchair. Where can I get help?")
    facts = result["facts"]
    assistance = next(i for i, fact in enumerate(facts) if fact["source_id"] == "svc-assistance")
    assert "check-in desk" in facts[assistance]["text"]
    first_right = next(i for i, fact in enumerate(facts) if fact["kind"] == "right")
    source = next(
        source
        for source in result["sources"]
        if source["url"].endswith("/travel-support-schiphol/")
    )
    guidance = [fact["text"] for fact in facts[:first_right] if fact["source_id"] == source["id"]]
    assert assistance < first_right
    assert any("Check your email" in text for text in guidance)
    assert any("service desks are in the departure halls" in text for text in guidance)
    assert {"eu261", "eu1107", "svc-assistance"} <= {source["id"] for source in result["sources"]}
    if not flight:
        assert any(
            fact["kind"] == "uncertainty" and "Enter your flight number" in fact["text"]
            for fact in facts
        )
        assert all(fact["source_id"] != "schiphol" for fact in facts)


def test_chat_can_explain_rebooking_without_a_flight_number(ask):
    result = ask("What if I cannot rebook online?")

    assert result["parsed"]["flight"] is None
    assert any("go to the airline desk" in fact["text"] for fact in result["facts"])
    assert any(source["url"].endswith("/travel-support-schiphol/") for source in result["sources"])


@pytest.mark.parametrize(
    "message", ["I left my phone on my flight", "Я потерял телефон в аэропорту"]
)
def test_chat_shows_lost_property_options_with_one_official_source(ask, message):
    result = ask(message, flight="KL1234")

    assert result["flight"] is None and not result["flight_from_memory"]
    assert result["headline"] == "Lost property at Schiphol"
    (source,) = result["sources"]
    assert source["url"].endswith("/lost-found-objects/")
    assert all(fact["source_id"] == source["id"] for fact in result["facts"])
    texts = [fact["text"] for fact in result["facts"]]
    assert any(text.startswith("If you are still at Schiphol") for text in texts)
    assert any("Kelderplein" in text for text in texts)
    assert any(
        "If you have already left the airport, fill in the Lost & Found form" in text
        for text in texts
    )


@pytest.mark.parametrize("message", ["My suitcase didn't arrive", "My checked baggage is delayed"])
def test_chat_directs_missing_checked_baggage_to_the_airline(ask, message):
    result = ask(message, flight="KL1234")

    assert result["parsed"] == {"flight": None, "topics": ["missing_checked_baggage"]}
    (fact,) = result["facts"]
    assert "contact your airline" in fact["text"]
    assert any(source["url"].endswith("/lost-found-objects/") for source in result["sources"])


def test_unverified_law_and_service_text_are_withheld(monkeypatch):
    service = dict(kb.service("assistance"), verified=False, where="unverified directions")
    article = dict(
        kb.articles_for("reduced_mobility")[0], verified=False, text="unverified legal text"
    )
    monkeypatch.setattr(kb, "articles_for", lambda topic: [article])
    monkeypatch.setattr(kb, "service", lambda name: service)
    answer = compose(intent.rule_parse("I use a wheelchair"))

    assert kinds(answer) == ["uncertainty", "uncertainty"]
    assert "unverified directions" not in answer.facts[0].text
    assert "consult the official source" in answer.facts[1].text
    assert "unverified legal text" not in answer.facts[1].text
    assert set(answer.sources) == {"eu1107", "svc-assistance"}


def test_missing_gate_produces_a_check_screens_message(monkeypatch):
    flight = dataclasses.replace(cache.get("KL0645"), gate=None, statuses=("GCL",))
    monkeypatch.setattr(cache, "get", lambda flight_no: flight)
    answer = compose(intent.rule_parse("KL0645"))

    assert kinds(answer) == ["info", "uncertainty"]
    assert "Check the departure screens for the gate number" in answer.facts[1].text


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("When does boarding for kl 0645 start?", "Expected boarding start: 12:40."),
        (
            "When does boarding for HV5678 start?",
            "Schiphol has not provided a boarding start time.",
        ),
        ("When does boarding start?", "Enter the flight number from your boarding pass"),
    ],
)
def test_chat_answers_boarding_questions(monkeypatch, ask, message, expected):
    monkeypatch.setattr(llm, "enabled", lambda: False)
    assert any(expected in fact["text"] for fact in ask(message)["facts"])


def test_gate_change_keeps_the_delay_and_its_source():
    answer = compose(intent.rule_parse("HV5678"))

    assert answer.headline.endswith("Gate change")
    assert any(
        fact.text == "Expected departure: 18:10, which is 2 h 40 min late."
        and fact.source_id == "schiphol"
        for fact in answer.facts
    )
    assert any(fact.kind == "right" and "Art. 6" in fact.text for fact in answer.facts)


def test_stale_gate_closing_points_to_live_screens(monkeypatch):
    freshness = dict(cache.freshness(), mode="stale")
    flight = dataclasses.replace(cache.get("KL0645"), statuses=("GCL",))
    monkeypatch.setattr(cache, "freshness", lambda *args: freshness)
    monkeypatch.setattr(cache, "get", lambda flight_no: flight)
    answer = compose(intent.rule_parse("KL0645"), "lounge-2", 1)

    assert answer.data_mode == "stale"
    assert "live information" in answer.facts[0].text
    assert answer.sources["schiphol"].fetched_at == freshness["fetched_at"]
    assert "action" not in kinds(answer)
    assert not answer.route_step_count and not answer.map_links
    assert any(fact.text == "Departure gate: E18." for fact in answer.facts)


def test_arrival_tomorrow_reports_a_later_landing(monkeypatch):
    landing = datetime.fromisoformat("2026-11-29T01:00:00+01:00")
    flight = dataclasses.replace(
        cache.get("KL1999"), statuses=("TOM",), estimated=landing, actual=None
    )
    monkeypatch.setattr(cache, "get", lambda flight_no: flight)
    answer = compose(intent.rule_parse("KL1999"))

    assert any(fact.text == "Expected landing: 01:00 (29 Nov)." for fact in answer.facts)
    assert all("departure" not in fact.text for fact in answer.facts)


def test_cancelled_flight_does_not_publish_old_boarding_time(monkeypatch):
    boarding = datetime.fromisoformat("2026-11-28T13:35:00+01:00")
    flight = dataclasses.replace(cache.get("KL1234"), boarding_time=boarding)
    monkeypatch.setattr(cache, "get", lambda flight_no: flight)
    answer = compose(intent.rule_parse("When does boarding for KL1234 start?"))

    assert answer.headline.endswith("Cancelled")
    assert all("13:35" not in fact.text for fact in answer.facts)


def test_validator_rejects_changed_numbers():
    assert validator.same_facts("Gate D7 at 14:05", "Выход D7 в 14:05")
    assert not validator.same_facts("Gate D7 at 14:05", "Выход D8 в 14:05")
    assert not validator.same_facts("EUR 250", "EUR 600")


@pytest.mark.parametrize(
    ("original", "translation"),
    [
        ("Gate D7 at 14:05", "Выход D7"),
        ("From D7 to D8", "С D8 на D7"),
        ("D7 remains D7", "По-прежнему D7"),
        ("Flight 5J123 from EHAM", "Рейс 5K123 из EHAM"),
        ("Scheduled 2026-11-28T14:05:00+01:00", "По расписанию 2026-11-28T14:05:00-01:00"),
        ("Reg. 1107/2006 Art. 7-8", "Регламент 1107/2006 ст. 7 и 8"),
        ("Ask at an information desk.", "Подробнее на https://example.com."),
        ("Ask at an information desk.", "Подробнее на HTTPS://example.com."),
    ],
)
def test_validator_requires_all_literal_values_in_order(original, translation):
    assert not validator.same_facts(original, translation)


def _fake_llm(monkeypatch, reply):
    async def complete(system, *_args, **_kwargs):
        if system.startswith("Translate the passenger question into English"):
            return json.dumps({"question": "Where can I find a drugstore?"})
        return json.dumps(reply)

    monkeypatch.setattr(llm, "enabled", lambda: True)
    monkeypatch.setattr(llm, "_complete", complete)


@pytest.mark.parametrize(
    ("reply", "topics"),
    [
        ([], ["unknown"]),
        ({"topics": None, "flight": "KL1234"}, ["unknown"]),
        ({"topics": "pharmacy"}, ["unknown"]),
        ({"topics": ["pharmacy", {}, "invalid", "pharmacy"], "flight": "KL1234"}, ["pharmacy"]),
    ],
)
def test_chat_validates_llm_intent(monkeypatch, ask, reply, topics):
    _fake_llm(monkeypatch, reply)
    assert ask("Où trouver une officine ?")["parsed"] == {"flight": None, "topics": topics}


@pytest.mark.parametrize(
    ("reply", "translated"),
    [
        (["unexpected top-level result"], False),
        ({"lines": None}, False),
        ({"lines": ["Рейс KL0645 (JFK): посадка"]}, False),
        (
            {
                "lines": [
                    "Посадка",
                    None,
                    "Посадка у выхода E18.",
                    "Начало посадки: 2026-11-28T12:40:00+01:00.",
                ]
            },
            False,
        ),
        (
            {
                "lines": [
                    "Рейс KL0645 (JFK): посадка",
                    "Статус BRD: посадка.",
                    "Посадка началась у выхода E18.",
                    "Ожидаемое начало посадки: 2026-11-28T12:40:00+01:00.",
                ]
            },
            False,
        ),
        (
            {
                "lines": [
                    "Рейс KL0645 (JFK): посадка",
                    "Статус BRD: посадка. Вылет по расписанию: 13:20, терминал 2.",
                    "Посадка началась у выхода E18.",
                    "Ожидаемое начало посадки: 12:40.",
                ]
            },
            True,
        ),
    ],
)
def test_chat_preserves_sources_and_falls_back_on_invalid_translation(
    monkeypatch, ask, reply, translated
):
    _fake_llm(monkeypatch, reply)
    baseline = ask("KL0645")
    result = ask("KL0645", lang="ru")
    assert result["translated"] is translated
    if translated:
        assert [result["headline"], *(fact["text"] for fact in result["facts"])] == reply["lines"]
        assert result["sources"] == baseline["sources"]
        assert [fact["source_id"] for fact in result["facts"]] == [
            fact["source_id"] for fact in baseline["facts"]
        ]
    else:
        assert result == baseline
