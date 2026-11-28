# Unanswered questions and excluded evidence

Status: **2026-11-28**, after the browser continuation. There are 147 entries;
coverage and exact validation output are in [REPORT.md](REPORT.md). A research lead
or inaccessible page does not authorize an answer. Never infer a missing fact.

## Remaining gaps by priority

1. **Disruptions and transfers — partly closed.** Airline rebooking contact,
   Arrivals 2 information point, departure-hall service desks, missed/cancelled
   connection help and T2/T4/T6/T9 listings are now verified from
   [travel support](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/travel-support-schiphol/)
   and [transfer desks](https://www.schiphol.nl/en/at-schiphol/services/transferdesk/).
   The generic airline-to-desk prose mentions more desks than the four listing
   cards; an exhaustive airline assignment is not inferred. Individual itinerary
   transfer/security/visa eligibility and minimum connection times remain open.
2. **Assistance — booking/reporting closed; exact call-point map open.**
   [Requesting assistance](https://www.schiphol.nl/en/assistance/request/) and
   [departures](https://www.schiphol.nl/en/assistance/for-departures-from-schiphol/)
   support the added request, late-request, pickup and departure-hall help entries.
   Individual call-point positions are in a PDF hosted outside the allowed domains:
   https://assets.ctfassets.net/biom0eqyyi6b/2tae1XfMGSG6SsKBV6MaP7/8c530bf8181e8a5042bff604627f51f5/Locaties_meldpalen_op_Schiphol_voor_op_website.pdf
   It was not opened or used as evidence. No precise mapped position is guessed.
3. **EU261 Articles 4–9/11 and Regulation 1107/2006 primary text — still open.**
   https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32004R0261
   — **bot challenge**, 2026-11-28. Normal download after robots permission returned
   HTTP 202 with AWS WAF `challenge.js` and “In order to continue, we need to verify
   that you're not a robot.” Stopped all access to eur-lex.europa.eu immediately;
   no browser attempt, alternate endpoint, challenge execution, spoofing or retry.
   Regulation 1107/2006 was consequently not retried. No direct regulation-text
   entries accepted. The first run also saw a future 2027 consolidation and a
   historical Article 17 reporting deadline; neither is a current entitlement.
4. **Facilities — basic coverage closed; details remain.** Pharmacy, first aid,
   Wi-Fi, ATM existence/currency exchange, powerbanks, meditation/prayer and Baby
   Care Lounge now have browser evidence. Still open: exact ATM positions, Boots
   opening hours, all Travelex desks, ordinary sockets elsewhere, and family
   services beyond the Baby Care Lounge. The Baby Care Lounge's intercontinental
   traveller access restriction is retained. Travelex promotion and powerbank
   purchase price were omitted as changeable commercial offers.
5. **Lost property and storage — partly closed.**
   [Lost & Found](https://www.schiphol.nl/en/at-schiphol/services/lost-found-objects/)
   supports reporting/collection, Kelderplein and Holland Boulevard desks, checked
   baggage airline contact and items left on planes. Arrivals desk hours remain
   unverified. Prose names Lounge 1, but the after-security tab lists only Holland
   Boulevard; Lounge 1 was omitted pending clarification.
   [Storage](https://www.schiphol.nl/en/at-schiphol/services/luggage-storage/)
   now supports location, hours, limits and collection before security. Locker
   price lacks a displayed charging period, so no tariff is asserted. Other
   storage and purchase prices were not added in this continuation.
6. **Arrival/check-in/security — basic preparation closed; exceptions open.**
   Current Schiphol pages support airline arrival-advice route, extra-time
   circumstances, desk lookup, kiosk colours and screening preparation. No fixed
   arrival deadline is inferred. The [check-in page](https://www.schiphol.nl/en/prepare-for-your-flight-at-schiphol/check-in/)
   general self-service airline list differs from its hall-specific list for
   Aegean/Easyjet; airline-to-hall drop-off assignments are omitted. Full prohibited
   items, medical documentation, baby-food exceptions and individual screening
   exceptions remain unverified locally. General EU entries are narrower guidance.
7. **Parking/taxi/bus — basic coverage closed; live details open.** Selected
   addresses/reservation/P3 shuttle, official taxi rank/app pickup, ticket machines,
   397/N97 routes and bus renovation warning are retained. No current fare,
   live timetable, fixed bus bay or exhaustive parking conditions are inferred.
   Old https://www.schiphol.nl/en/from-to-schiphol/public-transport/ displayed a
   missing-page screen. The current [public-transport page](https://www.schiphol.nl/en/from-to-schiphol/by-public-transport/)
   was found via the taxi page. Parking's universal ten-minute terminal-access
   claim differs from the P12 table's 10–15 minutes; no universal transfer time
   added. Bus Travel Ticket wording about every Amsterdam train station is
   unclear and excluded; no eligibility or routing inferred from it.
8. **Sturgeon — prior access gap closed, broader law still incomplete.** The old
   [Curia document](https://curia.europa.eu/juris/document/document.jsf?docid=73703&doclang=EN)
   redirected to [the full InfoCuria judgment](https://infocuria.curia.europa.eu/tabs/document?source=document&docid=73703&doclang=EN),
   which rendered after settling. Three entries cover the operative-part
   delay/cancellation distinction, final-arrival threshold and extraordinary-
   circumstances exception. Compensation bands/reductions, technical-fault cases,
   subsequent judgments and complete present-day eligibility remain incomplete.
   This does not replace the missing direct regulation article coverage.

No bot challenge was encountered on Schiphol or Curia in this continuation.
No contradiction with the original 81 entries was found in the collected Sturgeon
holdings. The original entries are unchanged. No full regulation article-level
contradiction review can be claimed while those texts remain uncollected.

## First-run exclusions still applicable

- [Your Europe main air-rights page](https://europa.eu/youreurope/citizens/travel/passenger-rights/air/index_en.htm)
  stated a 3,000 km middle assistance band, whereas the EU261 Article 6 text read
  in the first run stated 3,500 km. The page was excluded in full and has not been
  reinstated. The [separate air-rights FAQ](https://europa.eu/youreurope/citizens/travel/passenger-rights/air/faq/index_en.htm)
  gave a blanket two-hour care statement without distance qualifications and was
  likewise excluded. The retained reduced-mobility FAQ is a different page.
- [NS airport overview](https://www.ns.nl/en/travel/destinations/taking-the-train-to-the-airport)
  included a fare labelled 2025; excluded in full. The 16/17-minute route figures
  seen in the first run were not resolved into a fixed journey time. No fixed
  platform is inferred; retained train entries use other official NS pages.
- [NS general check-in/out](https://www.ns.nl/en/travel/check-in-check-out)
  had an unclear starting event for its six-hour deadline; page not used.
- English ILT passenger-rights pages failed TLS certificate-chain verification.
  Verification was not disabled; Dutch official pages supplied retained guidance.
  Denied-boarding complaint procedures are not generalized to delay/cancellation.
- Baggage written-claim deadlines from the excluded main Your Europe page were
  not retained. No unspecified clock start is invented. Airline hold-baggage
  liability and local damage-reporting details remain incomplete.
- Individual eGate/EES, residence/nationality, passport/Schengen transfer and visa
  eligibility are not determined by the retained general entries. No personal
  eligibility decision is inferred from a snippet or a broad category alone.

The first run's urllib HTTP 403 failures no longer exclude pages with retained,
hash-verified browser snapshots. Remaining inaccessible or unclear material must
stay unanswered until independently verified under the same evidence rules.
