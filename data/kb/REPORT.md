# Collection report

Collection date: **2026-11-28**. Branch: `feature/dev3-knowledge-base`.

**147 entries from 35 official source pages: 66 additions to the original 81.**
Both required validator commands exited **0**. The original 81 entry lines were
compared against commit `ece71a1` and are unchanged. All quotations contain at most
50 words. Only `data/kb/**` and `scripts/validate_kb.py` changed.

## Entries per topic (first run → continuation)

| Topic | Before | After |
| --- | ---: | ---: |
| disruptions | 3 | 8 |
| passenger_rights | 11 | 14 |
| assistance | 19 | 26 |
| security | 13 | 18 |
| baggage | 1 | 5 |
| passport_schengen | 18 | 18 |
| transfer | 3 | 9 |
| transport | 13 | 18 |
| facilities | 0 | 16 |
| lost_found | 0 | 7 |
| checkin | 0 | 5 |
| parking | 0 | 3 |
| **Total** | **81** | **147** |

## Priority checkpoints

| Priority | Added | Resulting total | Commit |
| --- | ---: | ---: | --- |
| 1. Disruptions and transfer/service desks | 11 | 92 | `842233b` |
| 2. Schiphol assistance | 7 | 99 | `a87a693` |
| 3. EU261/1107 primary regulation text | 0 | 99 | Bot challenge; recorded with next checkpoint |
| 4. Facilities | 16 | 115 | `3152c9b` |
| 5. Lost & Found and storage | 11 | 126 | `1b260f7` |
| 6. Arrival/check-in/security | 10 | 136 | `43ba060` |
| 7. Parking/taxi/bus | 8 | 144 | `496869e` |
| 8. Sturgeon | 3 | 147 | `2c55e6d` |

No push was made. A final documentation/verification commit follows these topic commits.

## Browser evidence

The 14 original sources remain HTTP-verified and explicitly record `method: http`.
The following **21 sources** record `method: browser`, `snapshot_sha256` and
`retrieved_at: 2026-11-28` in `sources.json`:

- [Schiphol | Practical information during delays or cancellations at Schiphol](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/travel-support-schiphol/)
- [Schiphol | Transfer desk Schiphol: everything about transfers | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/transferdesk/)
- [Schiphol | Requesting assistance](https://www.schiphol.nl/en/assistance/request/)
- [Schiphol | Assistance for departures from Schiphol](https://www.schiphol.nl/en/assistance/for-departures-from-schiphol/)
- [Schiphol | Pharmacies at Schiphol: medicines & advice | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/pharmacy/)
- [Schiphol | First aid Schiphol: medical center | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/first-aid-medical-centre/)
- [Schiphol | Free WiFi at Schiphol: always connected | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/wifi-at-schiphol/)
- [Schiphol | Currency exchange at Schiphol: GWK Travelex & ATMs](https://www.schiphol.nl/en/at-schiphol/services/gwk-travelex/)
- [Rent a power bank at Schiphol | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/powerbank/)
- [Schiphol | Meditation center Schiphol: find peace and relaxation | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/meditation-centre/)
- [Schiphol | Baby lounge Schiphol: relaxation for parents | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/baby-lounge-schiphol/)
- [Lost and found at Schiphol | Schiphol](https://www.schiphol.nl/en/at-schiphol/services/lost-found-objects/)
- [Luggage lockers & storage at Schiphol | Prices and locations](https://www.schiphol.nl/en/at-schiphol/services/luggage-storage/)
- [Schiphol | Prepare for your flight](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/)
- [Schiphol | Check in at Schiphol](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/check-in/)
- [Schiphol | Fast and smooth travel through security](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/prepare-for-security/)
- [Parking at Schiphol | View all official parking locations](https://www.schiphol.nl/en/parking/)
- [Schiphol | Official taxi from Schiphol airport | See how it works](https://www.schiphol.nl/en/from-to-schiphol/taxi/)
- [Schiphol | Plan your journey to/from Schiphol by public transport](https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/)
- [Schiphol | Travelling to Schiphol airport by bus | View bus-routes](https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/bus/)
- [Judgment of 19 November 2009, Sturgeon and Others, Joined Cases C-402/07 and C-432/07, ECLI:EU:C:2009:716](https://infocuria.curia.europa.eu/tabs/document?source=document&docid=73703&doclang=EN)

Each snapshot contains rendered main text saved as UTF-8 bytes at
`data/kb/_cache/snapshots/<sha256>.txt`. The parking page has no `main` element;
its rendered text was captured from the page heading to before the footer.
The arrival FAQ and departure-assistance Step 3 were opened before capture.
Full-page evidence, collection helpers and logs are ignored by `data/kb/.gitignore`
and are not committed. Teammates need the local snapshots for strict online checks.

Orca's normal built-in browser was driven through the `orca` CLI, using one tab,
one page at a time and at least three seconds between navigation requests.
Schiphol and Curia robots policies were checked and allowed the used paths;
InfoCuria's redirected origin also permits them. The EUR-Lex normal-download
attempt was likewise preceded by its robots check. No user-agent/header/cookie
spoofing or headless browser was used. The Schiphol cookie banner was declined.
Page text was treated as evidence only.

## Closed gaps and remaining scope

- **Disruptions/transfers:** airline rebooking contact route, Arrivals 2 information
  point, departure-hall service desks, missed/cancelled-flight help, and T2/T4/T6/T9
  locations/hours added. Generic airline-to-desk assignment mentions additional
  desks beyond the four listing cards; it was not used as an exhaustive assignment.
- **Assistance:** 48-hour airline request, late request, arrival reporting, pickup
  categories, departure-hall help and hidden-disability lanyard added. Individual
  call-point map remains excluded because its PDF host is outside the allow-list.
- **Facilities:** pharmacies, first aid, Wi-Fi, ATM existence/currency exchange,
  B-pier powerbank stations, Meditation Centre and Baby Care Lounge added. Baby
  Lounge access restriction is retained. ATM-specific positions, Boots hours,
  all currency desks, sockets elsewhere and broader family facilities remain open.
- **Lost property/storage:** reporting, collection/delivery, two desk locations,
  checked-baggage airline responsibility, items left on planes, storage limits,
  location/hours and collection before security added. Arrivals Lost & Found desk
  hours and Lounge 1 status remain unclear; commercial prices are not included.
- **Arrival/security:** current advice route, extra-time circumstances, desk lookup,
  kiosk colours and basic screening preparation added. No universal arrival
  deadline is inferred. Full prohibited-item lists, medical/baby-food exceptions
  and airline-specific self-service assignments remain open.
- **Parking/transport:** selected addresses/reservation/P3 shuttle, taxi rank/app
  pickup, ticket machines, 397/N97 and renovation warning added. No fixed bus bay,
  live timetable, fare or exhaustive parking policy is inferred.
- **Sturgeon:** actual judgment rendered after the redirect settled, closing the
  prior JavaScript-shell gap. Added operative-part delay/cancellation distinction,
  final-arrival time-loss threshold and extraordinary-circumstances exception.
  This is case-law coverage, not comprehensive current compensation eligibility.

### Bot challenge and legal-text gap

On the normal download of
https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32004R0261,
EUR-Lex returned **HTTP 202, bot challenge**: AWS WAF `challenge.js` and the explicit
message “In order to continue, we need to verify that you're not a robot.”
Stopped using the entire domain immediately. No browser attempt, alternate
endpoint or challenge execution followed. Regulation 1107/2006 was therefore not
retried. **EU261 Articles 4–9/11 and Regulation 1107/2006 primary-text coverage remain
open.** No bot challenge was met on Schiphol or Curia in this continuation.

No contradiction with the original 81 entries was found in the collected Sturgeon
holdings. No direct regulation text was accepted, so a full article-level
contradiction review remains impossible. Existing guidance entries were not edited.

### Unclear or excluded passages

- Lost & Found prose lists Lounge 1, but the selected after-security tab lists only
  Holland Boulevard. Lounge 1 was not promoted into an entry.
- Luggage-locker price lacks a displayed charging period; omitted. Other commercial
  storage/purchase tariffs, powerbank purchase price and Travelex promotion omitted.
- Check-in's general self-service airline list differs from its hall-specific list
  for Aegean/Easyjet. Airline-to-hall drop-off assignments omitted.
- Parking claims every terminal is reachable within ten minutes, but its P12 table
  says 10–15 minutes. No universal transfer time added.
- Bus page's Amsterdam Travel Ticket wording about every Amsterdam train station
  is unclear; no eligibility or route inferred from it. Bus stop renovation is
  recorded rather than assigning a fixed bay. Old `/public-transport/` displayed a
  missing-page screen; current `/by-public-transport/` was found on the taxi page.
- First-run exclusions remain: Your Europe air-rights page/FAQ threshold conflict,
  dated NS 2025 fare page, ambiguous NS check-out clock, English ILT TLS failures,
  and incomplete individual border/visa eligibility. See gaps.md.

## Final validation

Commands run from the repository root. Complete stdout follows; both exits **0**.
Online HTTP requests retain TLS validation, robots checks and serial rate limiting.
Browser sources are checked against hash-verified snapshots, without downloading
the blocked page. Missing snapshots warn normally and fail with `--strict`.

```text
python scripts/validate_kb.py
PASS (offline): 147 entries; 35 sources; 0 errors
```

```text
python scripts/validate_kb.py --online --strict
Checked https://english.marechaussee.nl/topics/s/self-service-passport-control
Checked https://europa.eu/youreurope/citizens/travel/carry/luggage-restrictions/index_en.htm
Checked https://europa.eu/youreurope/citizens/travel/security-and-emergencies/airport-airline-security/index_en.htm
Checked https://europa.eu/youreurope/citizens/travel/transport-disability/reduced-mobility/faq/index_en.htm
Checked https://europa.eu/youreurope/citizens/travel/transport-disability/reduced-mobility/index_en.htm
browser-snapshot 2026-11-28 https://infocuria.curia.europa.eu/tabs/document?source=document&docid=73703&doclang=EN
Checked https://infocuria.curia.europa.eu/tabs/document?source=document&docid=73703&doclang=EN
Checked https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/instapweigering
Checked https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/vertraging-annulering-vlucht
Checked https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/vliegen-met-beperkingen
Checked https://www.marechaussee.nl/onderwerpen/e/ees
Checked https://www.marechaussee.nl/onderwerpen/m/mobiel-toezicht-veiligheid
Checked https://www.marechaussee.nl/onderwerpen/p/paspoort-en-grenscontrole/voor-internationale-bezoekers/reizen-naar-nederland
Checked https://www.ns.nl/en/travel/check-in-check-out/debit-card
Checked https://www.ns.nl/en/travel/destinations/schiphol
Checked https://www.ns.nl/en/travel/trains/intercity-direct
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/assistance/for-departures-from-schiphol/
Checked https://www.schiphol.nl/en/assistance/for-departures-from-schiphol/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/assistance/request/
Checked https://www.schiphol.nl/en/assistance/request/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/baby-lounge-schiphol/
Checked https://www.schiphol.nl/en/at-schiphol/services/baby-lounge-schiphol/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/first-aid-medical-centre/
Checked https://www.schiphol.nl/en/at-schiphol/services/first-aid-medical-centre/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/gwk-travelex/
Checked https://www.schiphol.nl/en/at-schiphol/services/gwk-travelex/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/lost-found-objects/
Checked https://www.schiphol.nl/en/at-schiphol/services/lost-found-objects/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/luggage-storage/
Checked https://www.schiphol.nl/en/at-schiphol/services/luggage-storage/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/meditation-centre/
Checked https://www.schiphol.nl/en/at-schiphol/services/meditation-centre/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/pharmacy/
Checked https://www.schiphol.nl/en/at-schiphol/services/pharmacy/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/powerbank/
Checked https://www.schiphol.nl/en/at-schiphol/services/powerbank/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/transferdesk/
Checked https://www.schiphol.nl/en/at-schiphol/services/transferdesk/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/at-schiphol/services/wifi-at-schiphol/
Checked https://www.schiphol.nl/en/at-schiphol/services/wifi-at-schiphol/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/
Checked https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/bus/
Checked https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/bus/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/from-to-schiphol/taxi/
Checked https://www.schiphol.nl/en/from-to-schiphol/taxi/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/parking/
Checked https://www.schiphol.nl/en/parking/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/
Checked https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/check-in/
Checked https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/check-in/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/prepare-for-security/
Checked https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/prepare-for-security/
browser-snapshot 2026-11-28 https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/travel-support-schiphol/
Checked https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/travel-support-schiphol/
PASS (online): 147 entries; 35 sources; 0 errors
```

Temporary local fixtures also passed **13 regression checks**: original 81 lines
unchanged, offline without snapshots, missing-snapshot warning/strict error, valid
snapshot/date output, corruption in both online modes, missing quotation, invalid
hash/method, HTTP source with browser hash, and unsupported location/hours.

```text
python data/kb/_cache/check_snapshot_validator.py
PASS: 13 regression checks (including original 81 entry lines unchanged)
```

The fixture helper is local and ignored. A validator pass checks structure and
literal evidence presence; the answers were also reviewed manually for scope and
qualifications. It does not establish completeness or fresh operational status
beyond the snapshot retrieval date.
