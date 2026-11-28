# Review fixes

1. **Token errors.** A rejected token request raises `AuthError` and records an error for the flight. Only the flight endpoint can confirm a missing number. `test_token_failure_leaves_flight_unconfirmed` covers token HTTP 400 and 404, checks that the cache has no fetch timestamp, and verifies the passenger sees the Schiphol outage message.

2. **Outage handling.** Concurrent callers share a refresh task for each normalized flight number. After a failure, callers receive the previous record, if available, for 30 seconds before another refresh can start. Token acquisition, flight requests, and retry delays share an eight-second deadline. The last attempt returns immediately on failure. An HTTP-date `Retry-After` uses a one-second delay. Five tests in [test_schiphol_client.py](../tests/test_schiphol_client.py) exercise these paths with a fake transport.

   | Behavior | Regression test |
   | --- | --- |
   | Concurrent lookups send one flight request | `test_concurrent_lookups_share_one_request` |
   | Failed refresh preserves the record and its timestamp until retry | `test_refresh_failure_serves_old_data_until_retry` |
   | Timeout, HTTP 429, and HTTP 503 skip the final sleep | `test_exhausted_retries_skip_final_sleep` |
   | The deadline spans OAuth and multiple flight requests | `test_request_budget_covers_token_and_retries` |
   | An HTTP date allows the next attempt to succeed | `test_retry_after_http_date_uses_one_second` |

3. **Chat validation.** FastAPI validates the language tag and caps `lang`, `spot`, and `flight` at 12, 40, and 12 characters. `test_chat_rejects_invalid_fields` checks HTTP 422 and identifies the rejected field, including overlong messages. `test_chat_accepts_valid_field_boundaries` exercises the accepted limits. The original overlong garbage flight payload now has a 422 assertion. `test_garbage_in_flight_field_is_ignored` retains its original response assertions with a malformed value inside the new limit.

4. **Browser flight memory.** `myFlight()` accepts a fresh record with a flight number of three to eight uppercase ASCII letters or digits. A corrupt or expired record clears the stored key and the in-tab copy. Two JavaScript tests run the chat page's script with fake storage and fetch. They cover malformed JSON, invalid types and characters, length boundaries, expiry, and the in-tab fallback when storage is unavailable. [Flight storage tests](../tests/flight-storage.test.mjs)

5. **Aircraft codes.** The parser filters aircraft models before checking the cache or requesting a flight. An explicit flight label still accepts ambiguous numbers such as `flight A320` and `Flight A3123`. `test_aircraft_model_is_skipped_even_if_known` covers all requested families. `test_explicit_flight_number_can_resemble_aircraft`, `test_gate_question_skips_aircraft_and_finds_the_flight`, and `test_boeing_number_after_airline_designator_is_a_flight` cover the surrounding wording and legitimate flight numbers.

6. **Per-flight errors and typing.** Answers use the error recorded for the requested number. A cached miss, a failed request, and a short number the live API could not check each receive the appropriate answer. `test_cached_missing_flight_after_unrelated_failure` and `test_failed_lookup_after_unrelated_success` exercise both lookup orders. `test_missing_or_unknown_route_area_stays_unknown` covers absent, null, and unrecognized Schengen codes. The probe sends string query parameters, including page zero. Mypy checked the application and probe.

## Verification

| Check | Result |
| --- | --- |
| `.venv\Scripts\ruff format app scripts tests` | Passed |
| `.venv\Scripts\ruff check app scripts tests` | Passed |
| `.venv\Scripts\python -m pytest -q` | 135 passed |
| `.venv\Scripts\python scripts\validate_kb.py` | 147 entries, 35 sources, zero errors (offline) |
| `node --test tests/flight-storage.test.mjs` | 2 passed |
| `.venv\Scripts\python -m mypy app scripts/probe_schiphol.py` | 11 source files passed |

The Python test run used `PYTHON_DOTENV_DISABLED=1`. Starlette emitted one deprecation warning for its HTTPX test client. All six findings are complete.
