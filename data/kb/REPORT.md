# Collection report

## Browser continuation — 2026-11-28

Priority 1 adds 11 entries: disruptions **3 → 8**, transfer **3 → 9**;
total **81 → 92**, sources **14 → 16**. The original 81 entries are unchanged.
Browser-collected pages: [disruption support](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/travel-support-schiphol/)
and [transfer desks](https://www.schiphol.nl/en/at-schiphol/services/transferdesk/).
Rendered `main.innerText` is saved as UTF-8 in ignored `_cache/snapshots/`, keyed
by SHA-256; source registry records method, digest and retrieval date.
Schiphol robots.txt was read first; neither path is disallowed. One browser tab,
more than three seconds between loads, no user-agent/header/cookie spoofing.
No bot challenge encountered. The cookie banner's Decline option was selected.

Closed: airline rebooking contact route, information/service-desk locations,
missed/cancelled-connection help and four transfer-desk locations/hours.
The generic airline-to-desk mapping mentions additional desks outside the four
listing cards; it was not used as an exhaustive operational assignment.
No primary-law text collected at this checkpoint, so no law contradiction review
is yet possible. Remaining priorities continue below in later checkpoints.

Checkpoint command: `python scripts/validate_kb.py`:
```text
PASS (offline): 92 entries; 16 sources; 0 errors
```
Full final online/strict output will be recorded at the end of this continuation.

Priority 2 adds 7 entries: assistance **19 → 26**, total **92 → 99**,
sources **16 → 18**. Browser sources:
[requesting assistance](https://www.schiphol.nl/en/assistance/request/) and
[departure assistance](https://www.schiphol.nl/en/assistance/for-departures-from-schiphol/)
(Step 3 opened before capturing rendered text). Closed: 48-hour airline request,
late request, arrival reporting, pickup categories, departure-hall assistance desk
and hidden-disability lanyard. Exact individual call-point locations remain open:
the page links its map to a PDF on assets.ctfassets.net, outside the allowed domains.
No bot challenge encountered. `python scripts/validate_kb.py`:
```text
PASS (offline): 99 entries; 18 sources; 0 errors
```

Priority 3: normal EUR-Lex EU261 HTML download returned HTTP 202 with an explicit
AWS WAF robot-verification challenge. Exact URL and evidence description are in
gaps.md. Stopped all EUR-Lex access immediately under the user's bot-challenge
rule, including the unattempted 1107/2006 text. No primary-law entries added;
no new primary-law contradiction with the original 81 entries can be evaluated.

Priority 4 adds 16 facility entries: facilities **0 → 16**, total **99 → 115**,
sources **18 → 25**. All seven sources were collected in the browser:
[pharmacy](https://www.schiphol.nl/en/at-schiphol/services/pharmacy/),
[first aid](https://www.schiphol.nl/en/at-schiphol/services/first-aid-medical-centre/),
[Wi-Fi](https://www.schiphol.nl/en/at-schiphol/services/wifi-at-schiphol/),
[currency and ATMs](https://www.schiphol.nl/en/at-schiphol/services/gwk-travelex/),
[powerbanks](https://www.schiphol.nl/en/at-schiphol/services/powerbank/),
[meditation](https://www.schiphol.nl/en/at-schiphol/services/meditation-centre/),
[Baby Care Lounge](https://www.schiphol.nl/en/at-schiphol/services/baby-lounge-schiphol/).
Closed: these services' basic use, selected literal locations/hours, and Baby Care
Lounge access restriction. Omitted promotional currency offer and powerbank
purchase price. ATM-specific positions, every Travelex desk, sockets throughout
the terminal, Boots hours and broader family facilities remain unverified.
No additional bot challenges. `python scripts/validate_kb.py`:
```text
PASS (offline): 115 entries; 25 sources; 0 errors
```

Priority 5 adds 11 entries: lost_found **0 → 7**, baggage **1 → 5**,
total **115 → 126**, sources **25 → 27**. Browser sources:
[Lost & Found](https://www.schiphol.nl/en/at-schiphol/services/lost-found-objects/)
and [luggage storage](https://www.schiphol.nl/en/at-schiphol/services/luggage-storage/).
Closed: desk/reporting/collection routes, checked-baggage airline responsibility,
items left on aircraft, storage location/hours/limits and pickup before security.
No storage prices added: the locker tariff lacks a time unit in its displayed
sentence; commercial tariffs and purchase prices remain outside this continuation.
Lost & Found prose names Lounge 1 while the selected after-security tab lists only
Holland Boulevard; Lounge 1 was not promoted into an entry pending clarification.
Arrivals Lost & Found opening hours are not asserted. No new bot challenges.
`python scripts/validate_kb.py`:
```text
PASS (offline): 126 entries; 27 sources; 0 errors
```

Priority 6 adds 10 entries: checkin **0 → 5**, security **13 → 18**,
total **126 → 136**, sources **27 → 30**. Browser sources:
[preparing for a flight](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/)
(arrival FAQ expanded), [check-in](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/check-in/),
and [security](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/prepare-for-security/).
Closed: current arrival-advice route, extra time circumstances, check-in desks and
kiosks, liquids/electronics in bags, empty bottles/pockets and outerwear.
No universal arrival deadline is inferred. Check-in's general self-service airline
list differs from its hall-specific list (Aegean/Easyjet); those assignments are
omitted. Medical/baby-food exceptions and full prohibited-item rules remain open.
No new bot challenges. `python scripts/validate_kb.py`:
```text
PASS (offline): 136 entries; 30 sources; 0 errors
```

Priority 7 adds 8 entries: parking **0 → 3**, transport **13 → 18**,
total **136 → 144**, sources **30 → 34**. Browser sources:
[parking](https://www.schiphol.nl/en/parking/),
[taxi](https://www.schiphol.nl/en/from-to-schiphol/taxi/),
[public transport](https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/),
[bus](https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/bus/).
Parking lacks a `main` element: captured rendered body text from its page heading
to before the footer instead. Closed: selected parking addresses/reservation and
P3 shuttle, taxi rank/app-pickup route, ticket-machine positions, 397/N97 routes
and bus-station renovation warning. The old `/public-transport/` URL displayed a
missing-page screen; the current path was discovered from the taxi page's link.
No bus bay is fixed during renovation. Parking says all terminals are reachable
within ten minutes but its P12 table says 10–15 minutes; no universal transfer
time was added. Bus page's Travel Ticket wording about every Amsterdam train
station is unclear; omitted. Fares, live timetables and exhaustive parking rules
remain open. No new bot challenges. `python scripts/validate_kb.py`:
```text
PASS (offline): 144 entries; 34 sources; 0 errors
```

Priority 8 adds 3 passenger_rights entries: **11 → 14**, total **144 → 147**,
sources **34 → 35**. Browser source:
[Sturgeon judgment](https://infocuria.curia.europa.eu/tabs/document?source=document&docid=73703&doclang=EN).
The old Curia link redirected to InfoCuria and, after settling, rendered the full
judgment. Both origins' robots policies permit the document path. Closed:
operative-part delay/cancellation distinction, final-arrival time-loss threshold
and extraordinary-circumstances exception. Entries describe this judgment's
holdings, not a complete present-day compensation calculator. Article-by-article
regulation coverage remains open; no substitute request to EUR-Lex was made.
No contradiction with the original 81 guidance entries was found in the collected
holdings. No new bot challenges. `python scripts/validate_kb.py`:
```text
PASS (offline): 147 entries; 35 sources; 0 errors
```
All 14 original HTTP sources now explicitly record `method: http`.

The report below is the **historical first-run report**, retained as provenance;
its zero operational counts and download-only evidence policy are superseded by
this continuation and the current README/validator.

Collection date: **2026-11-28**. Branch: `feature/dev3-knowledge-base`.

**81 entries from 14 official source pages. Both final validation commands exited 0.** Quotes contain at most 49 words. Only the six requested deliverables are intended for the commit; collection helpers, full-page caches, temporary fixtures and logs are removed.

This is a verified core with substantial coverage gaps. There are **no retained Schiphol operational entries and no primary-law article entries**: their independent downloads failed, or the source was excluded under the uncertainty rule. All `law_ref` values are null. No complete EU261 compensation calculator, article-by-article EU261/1107 coverage, or Sturgeon holding is claimed. The one baggage entry concerns airline cabin-size limits; the check-in topic has no arrival-time advice. Zero counts below mean the chatbot must leave those questions unanswered.

## Entries per topic

| Topic | Entries |
| --- | ---: |
| disruptions | 3 |
| passenger_rights | 11 |
| assistance | 19 |
| security | 13 |
| baggage | 1 |
| passport_schengen | 18 |
| transfer | 3 |
| transport | 13 |
| facilities | 0 |
| lost_found | 0 |
| checkin | 0 |
| parking | 0 |
| **Total** | **81** |

Sources are registered in `sources.json`: 14 distinct HTML pages from the permitted domains, with literal quotations in English or Dutch. No third-party copy or search snippet is used as evidence.

## Five most important gaps

1. **Disruption response and transfer/service desk locations:** Schiphol direct downloads return HTTP 403, preventing fresh verification of directions and hours.
2. **Primary passenger-rights law and case law:** EU261 failed re-verification with HTTP 202 after successful collection; Regulation 1107/2006 returned challenges; the Curia Sturgeon link returned a JavaScript shell. No primary-law draft entry survived. Dutch-authority complaint procedures remain available.
3. **Schiphol-specific assistance arrangements:** booking/call-point/pickup locations could not be re-verified. General assistance rights and complaint procedures are retained from separate official sources.
4. **Facilities:** pharmacy, first aid, cash/currency, Wi-Fi, charging, prayer space, family facilities and food cannot be answered with verified Schiphol locations/hours.
5. **Lost & Found and baggage storage:** local reporting and collection points, storage prices and durations are unverified.

Check-in arrival advice, parking, bus/taxi details and complete transfer/visa requirements are also gaps. See [gaps.md](gaps.md) for the exact official URLs, failure modes and scope of every omission.

## Excluded or uncertain pages

- **Schiphol operational pages:** HTTP 403; opening a page through the web reader did not substitute for the required fresh `urllib` check. URLs are recorded individually in [gaps.md](gaps.md).
- **[EU261 original text](https://eur-lex.europa.eu/legal-content/EN/TXT/?qid=1476179175834&uri=CELEX:32004R0261):** downloaded twice, then returned HTTP 202 during validation and three subsequent retries. All 46 draft primary-law entries were removed. Its future 2027 consolidation and historical Article 17 reporting deadline were not used as current entitlements.
- **[Regulation 1107/2006](https://eur-lex.europa.eu/eli/reg/2006/1107/oj) and [Sturgeon](https://curia.europa.eu/juris/document/document.jsf?docid=73703&doclang=EN):** no re-verifiable primary text; see the alternative URLs and results in gaps.md.
- **[Main Your Europe air-rights page](https://europa.eu/youreurope/citizens/travel/passenger-rights/air/index_en.htm):** its 3,000 km assistance band conflicts with the 3,500 km wording read in Article 6. The entire page, including otherwise plausible draft entries, was excluded.
- **[Your Europe air-rights FAQ](https://europa.eu/youreurope/citizens/travel/passenger-rights/air/faq/index_en.htm):** its blanket two-hour departure-care statement omits the distance-dependent thresholds in the primary text. Entire page excluded. The separate reduced-mobility FAQ is a different page and is retained.
- **[NS airport overview](https://www.ns.nl/en/travel/destinations/taking-the-train-to-the-airport):** contains a fare explicitly marked 2025. Entire page excluded, including station, trolley and surcharge facts. Other current NS pages supply the retained rail entries.
- **[NS general check-in/out page](https://www.ns.nl/en/travel/check-in-check-out):** unclear starting event for its six-hour deadline; page not used for entries.
- **English ILT pages:** TLS certificate-chain verification failed. Certificate checks were not disabled; Dutch official counterparts were used.
- **Individual eGate/EES eligibility:** no decision is inferred for a particular nationality or residence status. Retained EES entries state the cited procedure and categories only; complete eligibility is not determined by this KB.

## Final validation

Commands were run from the repository root with Python 3.14.6. These are their complete final stdout outputs. Both process exit codes were **0**.

```text
python scripts/validate_kb.py
PASS (offline): 81 entries; 14 sources; 0 errors
```

```text
python scripts/validate_kb.py --online
Checked https://english.marechaussee.nl/topics/s/self-service-passport-control
Checked https://europa.eu/youreurope/citizens/travel/carry/luggage-restrictions/index_en.htm
Checked https://europa.eu/youreurope/citizens/travel/security-and-emergencies/airport-airline-security/index_en.htm
Checked https://europa.eu/youreurope/citizens/travel/transport-disability/reduced-mobility/faq/index_en.htm
Checked https://europa.eu/youreurope/citizens/travel/transport-disability/reduced-mobility/index_en.htm
Checked https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/instapweigering
Checked https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/vertraging-annulering-vlucht
Checked https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/vliegen-met-beperkingen
Checked https://www.marechaussee.nl/onderwerpen/e/ees
Checked https://www.marechaussee.nl/onderwerpen/m/mobiel-toezicht-veiligheid
Checked https://www.marechaussee.nl/onderwerpen/p/paspoort-en-grenscontrole/voor-internationale-bezoekers/reizen-naar-nederland
Checked https://www.ns.nl/en/travel/check-in-check-out/debit-card
Checked https://www.ns.nl/en/travel/destinations/schiphol
Checked https://www.ns.nl/en/travel/trains/intercity-direct
PASS (online): 81 entries; 14 sources; 0 errors
```

The online run fetched all 14 retained pages afresh and found every quote after whitespace/case normalization. It did not use the collection cache. Requests were serial and rate-limited; robots checks and TLS verification remained enabled.

An earlier online run of the 89-entry draft exited 1 because EUR-Lex returned HTTP 202. The affected entries were removed. Later editorial review also removed every entry from the outdated/contradictory pages above, even where literal quote matching had passed. The final outputs above apply to the retained 81-entry set only.

The validator also passed 33 regression checks using temporary fixtures, including missing fields, malformed JSON, duplicate keys/IDs, NaN, invalid dates/topics/locations, spoofed source domains, empty/oversized quotes, source-registry errors, script-text exclusion, whitespace/case matching and a missing online quotation:

```text
PASS: 33 validator regression checks (temporary fixtures removed)
```

A passing validator establishes structural validity and literal quotation presence. The manual source/answer review is still necessary for meaning, qualifications and contradictions; that review is why some online-matching pages were excluded entirely.
