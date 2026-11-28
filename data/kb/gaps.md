# Unanswered questions and excluded evidence

## Continuation status — 2026-11-28

The historical gaps below describe the first run. Browser verification now closes
disruption contact routes and service/information-desk locations, plus four
transfer-desk listings and missed/cancelled-flight help. See REPORT.md and sources.json.
No bot challenges encountered on Schiphol in this continuation so far.
Assistance booking/reporting, pickup categories and departure-hall help are now
covered by the request and departure pages. Exact individual call-point locations
remain open: the request page links its map to
https://assets.ctfassets.net/biom0eqyyi6b/2tae1XfMGSG6SsKBV6MaP7/8c530bf8181e8a5042bff604627f51f5/Locaties_meldpalen_op_Schiphol_voor_op_website.pdf
which is outside the allowed domains and was not opened or used as evidence.
Remaining priorities are still open until explicitly closed in this section.

Priority 8 now has browser-verified Sturgeon operative-part entries. The old Curia
link redirected to InfoCuria, where the full judgment rendered after settling.
The three entries cover delay/cancellation distinction, final-arrival threshold
and extraordinary-circumstances proof. Technical-fault case law, compensation
bands/reductions and subsequent judgments are not comprehensively covered.
This does not close the missing EU261/1107 article-by-article primary-text gap.

Priority 7 closes selected parking addresses/reservation/P3 shuttle, taxi rank and
app pickup, ticket-machine positions and Amsterdam bus route numbers. Bus station
renovation is recorded: no fixed bay is inferred. Current public-transport URL is
`/en/from-to-schiphol/by-public-transport/`; the older `/public-transport/` displays
a missing-page message. Still open: live times, fares, bus bay changes, exhaustive
parking conditions. Parking's universal ten-minute terminal-access claim differs
from the 10–15-minute P12 table; no universal walking/transfer time is included.
Bus Travel Ticket wording referring to every Amsterdam train station is unclear
and excluded. No ticket eligibility or routing is inferred from that wording.

Priority 6 closes Schiphol arrival-advice route, desk lookup, kiosk colours,
extra-time circumstances and basic security preparation. No fixed arrival deadline
or individual eligibility is inferred. The check-in page's general self-service
airline list differs from its hall-specific list (Aegean/Easyjet); airline-to-hall
drop-off assignments are omitted as unclear. Full prohibited-item lists,
medicine documentation and baby-food exceptions remain unverified locally.

Priority 5 closes Lost & Found reporting, Kelderplein/Holland Boulevard desks,
collection/delivery, checked-baggage airline contact, and basic luggage storage
location/hours/maximum durations. Still open: Arrivals Lost & Found desk hours;
Lounge 1 desk status (prose names it but the after-security listing only shows
Holland Boulevard). No locker tariff is given because its displayed price lacks
a charging period. Other commercial storage/purchase tariffs were not added.

Priority 4 now covers pharmacy, first aid, Wi-Fi, currency exchange/ATM existence,
B-pier powerbank stations, Meditation Centre and Baby Care Lounge from browser
snapshots. Location/hours fields use literal page strings. Still open:
ATM-specific positions, exhaustive exchange-office coverage, Boots opening hours,
ordinary charging sockets and family services beyond the Baby Care Lounge.
Currency-page promotional discount and powerbank purchase price were deliberately
omitted as changeable commercial offers. No price inference is made.

Priority 3: https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32004R0261
— **bot challenge** on 2026-11-28. Normal download, after robots permission,
returned HTTP 202 containing AWS WAF challenge.js and the explicit message
"In order to continue, we need to verify that you're not a robot."
Stopped using the entire eur-lex.europa.eu domain immediately; no browser attempt,
alternate endpoint, cookie/header spoofing or challenge execution. Consequently
EU261 Articles 4–9/11 and Regulation 1107/2006 primary text remain uncollected.

Collection date: **2026-11-28**. Missing information is intentional. A page being listed below is not permission for the chatbot to answer from it. No fact from an inaccessible page was promoted into an entry. `Not found` below includes failure to find a version that can pass the required fresh standard-library download and literal-quote check.

## Five most important gaps

1. **Where exactly should a stranded passenger go, and what do EU261 Articles 1–17 say?** Schiphol's operational pages return HTTP 403 to direct downloads; [disruption support](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/travel-support-schiphol/) was opened through the web reader but cannot pass the independent `urllib` check. [Transfer desks](https://www.schiphol.nl/en/at-schiphol/services/transferdesk/) also failed direct download. The actual [EU261 original text](https://eur-lex.europa.eu/legal-content/EN/TXT/?qid=1476179175834&uri=CELEX:32004R0261) downloaded successfully twice, but returned HTTP 202 on online validation and all three subsequent retries. Its 46 primary-law draft entries were removed. No article-by-article primary-law coverage, desk T-number, gate range or desk hours are claimed. The main Your Europe air-rights page was also excluded in full because of the conflict described below; retained rights entries use Dutch authority pages.
2. **How is assistance booked and collected specifically at Schiphol, and what does Regulation 1107/2006 require article by article?** Schiphol's [assistance request page](https://www.schiphol.nl/en/assistance/request/) was opened but direct rechecks return HTTP 403. [Regulation 1107/2006](https://eur-lex.europa.eu/eli/reg/2006/1107/oj) and its [HTML text](https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32006R1107) return HTTP 202 / a JavaScript verification challenge. Thus no verified primary-law entries from 1107/2006, exact Schiphol call-point locations, or pickup arrangements are included. Accessible [Your Europe assistance guidance](https://europa.eu/youreurope/citizens/travel/transport-disability/reduced-mobility/index_en.htm) supplies a smaller set of general rights.
3. **What exactly did Sturgeon hold about delay compensation and exceptions?** Not found in a re-verifiable full judgment. The [Curia document link](https://curia.europa.eu/juris/document/document.jsf?docid=73703&doclang=EN) redirects to an InfoCuria JavaScript shell containing no judgment text; the [EUR-Lex judgment link](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:62007CJ0402) returns HTTP 202. The draft three-hour-delay entry from the main Your Europe page was removed when that entire page was excluded for a conflicting passage. No delay-compensation eligibility or amount is currently asserted.
4. **Where are medical help, pharmacies, cash/currency exchange, Wi-Fi, chargers, prayer space, family facilities and food, and when are they open?** No fresh re-verifiable Schiphol response. [Pharmacy](https://www.schiphol.nl/en/at-schiphol/services/pharmacy/), [first aid](https://www.schiphol.nl/en/at-schiphol/services/first-aid-medical-centre/), and [Wi-Fi](https://www.schiphol.nl/en/at-schiphol/services/wifi-at-schiphol/) were discovered on the official domain; the Wi-Fi direct download confirms HTTP 403. The other listings were not accepted from search snippets. No service existence, position, phone number, SSID, or hours are asserted in entries from these pages.
5. **Where are Lost & Found and baggage storage, and how can a passenger retrieve an item or suitcase?** No re-verifiable Schiphol response. [Lost & Found](https://www.schiphol.nl/en/at-schiphol/services/lost-found-objects/) and [luggage storage](https://www.schiphol.nl/en/at-schiphol/services/luggage-storage/) were discovered; the storage page returns HTTP 403. No locker price, maximum storage duration, collection location, lost-passport phone number, or handling-company desk is included.

## Further coverage gaps

- **Schiphol security filters, which screening lane to use, liquids remaining inside bags, empty bottles, medicine documentation, baby-food exceptions and precise prohibited-item sizes:** direct downloads of [security preparation](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/prepare-for-security/), [liquids](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/liquids-in-hand-baggage/), and [prohibited items](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/list-of-prohibited-items/) return HTTP 403. General EU liquid and scanner rules are retained from Your Europe. No Schiphol-specific scanner procedure or lane assignment is inferred.
- **Hold baggage, odd-sized baggage, missing suitcase reporting desks, baggage belts and local damage reporting:** [Schiphol hold baggage](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/odd-sized-baggage/) returns HTTP 403. Only the general cabin-size responsibility entry remains; airline-liability and claim-deadline entries were removed with the excluded main Your Europe rights page. Local instructions are missing.
- **Passport control for each transfer combination, whether security is repeated, baggage through-checking, minimum connection times and visas for a specific itinerary:** not found in a re-verifiable Schiphol source. [Schiphol passport information](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/passports-and-travel-documents/) and [transfers](https://www.schiphol.nl/en/transfers/) are research leads, not retained evidence. The actual Marechaussee pages support only the narrower entries present in the KB. Do not infer transfer/visa eligibility from Schengen terminology or a passenger's nationality alone.
- **Universal check-in deadlines and how early to arrive at Schiphol:** no re-verifiable Schiphol evidence for a general recommendation. [Preparing for a flight](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/) is a research lead. EU261 Article 3's check-in eligibility condition is not a recommendation to arrive at the airport 45 minutes before a flight. It is not stored as arrival advice.
- **Bus numbers, bus fares, taxi ranks, taxi prices, parking products, tariffs, booking rules and shuttle hours:** not found in a re-verifiable allowed page during this collection. [Public transport](https://www.schiphol.nl/en/from-to-schiphol/public-transport/), [taxi](https://www.schiphol.nl/en/from-to-schiphol/taxi/), and [parking](https://www.schiphol.nl/en/parking/) are official research leads, not opened evidence for entries. No operator websites outside the allow-list were used. No live train timetable, platform or fare is asserted.

## Unclear, conflicting or outdated passages deliberately excluded

- **NS Amsterdam–Schiphol journey time/fare/platform:** the actual [NS airport page](https://www.ns.nl/en/travel/destinations/taking-the-train-to-the-airport) quotes a single fare explicitly labelled **2025**, while collection is in 2026. Its 17-minute time differs from the 16-minute figure surfaced by the [route-page discovery result](https://www.ns.nl/en/routes/amsterdam-to-schiphol-airport), which was not used as evidence. The outdated page was excluded in full, including its station/trolley/surcharge facts. No definitive time or current fare is retained. The platform statement on the [other NS Schiphol page](https://www.ns.nl/en/travel/destinations/schiphol) is qualified and instructs checking current boards; no fixed platform is asserted. Separate current pages support ticket purchases, contactless travel and narrower Intercity direct facts.
- **Your Europe Article 6 distance threshold:** [air passenger rights](https://europa.eu/youreurope/citizens/travel/passenger-rights/air/index_en.htm) says **3,000 km** in its middle assistance-distance band. The [EU261 Article 6(1)(b) text read during collection](https://eur-lex.europa.eu/legal-content/EN/TXT/?qid=1476179175834&uri=CELEX:32004R0261) says **3500 kilometres**. The entire Your Europe page was excluded, not just the conflicting paragraph. Because the primary page then failed online verification, its threshold entry was also removed; no threshold is chosen by guesswork.
- **EU261 Article 17 and future amendments:** the EUR-Lex original text read during collection calls for a report by 1 January 2007 and links to a consolidation dated **2027-10-23**. The historical deadline and future wording are excluded. All primary-law draft entries were subsequently removed after fresh online checks failed. Guidance entries do not provide complete cancellation notice exceptions, compensation amounts/reduction thresholds or downgrade bands. Do not use this KB as a complete eligibility calculator.
- **Your Europe flight-rights FAQ:** the actual [separate FAQ page](https://europa.eu/youreurope/citizens/travel/passenger-rights/air/faq/index_en.htm) says that a departure delay of two hours or more requires care, without distance qualifications. The primary Article 6 text read during collection has different thresholds by distance category. The FAQ is excluded in full rather than treating that broad statement as a universal rule. This exclusion does not concern the separate reduced-mobility FAQ used in retained entries.
- **Lost/damaged baggage claim clock:** the excluded main Your Europe page gives a seven-day written-claim statement without specifying the starting point in that sentence. No answer invents that starting point. Its 21-day delayed-baggage entry was also removed when the whole page was excluded.
- **NS general check-out deadline:** the opened [general check-in/out page](https://www.ns.nl/en/travel/check-in-check-out) describes a six-hour deadline using “after your journey” without making the starting event sufficiently clear for a safe deadline answer. This page is not used for entries. No check-out deadline is inferred.
- **ILT complaint types:** the opened [delay/cancellation page](https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/vertraging-annulering-vlucht) says reports are not decided individually; the opened [denied-boarding page](https://www.ilent.nl/onderwerpen/luchtvaart/passagiers-en-omwonenden-luchtvaart/instapweigering) describes individual examination. Entries retain the relevant complaint type. A denied-boarding procedure is not generalised to cancellation claims. Full geographic, package-travel and filing eligibility must be checked on the relevant page before applying to a particular case.
- **English ILT pages:** attempts to read [the English complaints page](https://english.ilent.nl/topics/passenger-rights/complaints-and-feedback) and [English passenger rights](https://english.ilent.nl/topics/aviation/passengers-and-residents-near-airports/passenger-rights) failed TLS certificate-chain verification. Certificate verification was not disabled. Equivalent Dutch official pages were used instead.
- **eGate/EES nationality eligibility:** detailed Marechaussee and Schiphol discovery results differ in specificity; a snippet is not sufficient to resolve eligibility. The retained passport entries avoid making an age, nationality, residence-status or EES exemption determination. Consult the current [Marechaussee eGate page](https://english.marechaussee.nl/topics/s/self-service-passport-control) for the complete conditions.
