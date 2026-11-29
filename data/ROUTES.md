# QR walking routes at Schiphol

Checked on 29 November 2026. The four QR spots have 64 destination entries. The count treats the two pharmacy entrances and the two sections of D pier separately. **21 entries have verified walking directions.**

| QR origin | Verified facilities | Verified gate approaches |
| --- | --- | --- |
| Arrivals 2 | Departure Hall 2 pharmacy via desk 16, Boots near Arrivals 1, Kelderplein Lost & Found, Baggage Storage | None |
| Lounge 1 | None | B and C via Transfer Desk T2, D59–D87 upstairs on level 2 |
| Lounge 2 | Meditation Centre upstairs, Baby Care Lounge on Holland Boulevard | D1–D57, E, F, G, H |
| E pier | Meditation Centre via Lounge 2, Baby Care Lounge on Holland Boulevard | D1–D57, E, F, G, H |

I opened the official map in Chrome and checked the named places, floors, connecting paths and level changes in the map data loaded by that page. For example, the level 1 path from Lounge 2 to E18 passes Transfer Desk T5 and the E pier entrance. Gate routes describe the approach to the pier. Individual boarding doors can be on other floors, including some B gates. Each step in [routes.json](routes.json) links to its map location or a Schiphol knowledge-base entry. [Official map](https://www.schiphol.nl/en/airport-maps/) · [Transfer Desk T5](https://www.schiphol.nl/en/airport-maps/?location=4w0ILBZG2ln2QSJpkGtG1x) · [Gate E18](https://www.schiphol.nl/en/airport-maps/?location=3W6PJleBVeC6kImegkicoM)

## Why 43 entries have no verified walking route

- **Airside First Aid from Lounge 2 or E pier (2).** Schiphol describes an entrance from Lounge 2. The map has one level 2 First Aid pin for the service. Its walking connection from Arrivals 2 and the approach from desk 16 support the public entrance. The paths I could trace from the airside spots went via Arrivals. The app keeps the published level and First Aid signs and flags the airside walk as unverified. [First Aid pin](https://www.schiphol.nl/en/airport-maps/?location=7z7XdinSKcwkwyaeKg8wsK) · [Desk 15/16](https://www.schiphol.nl/en/airport-maps/?location=3km5IsXH56oqacuqEAcgeO) · [Schiphol pharmacy](https://www.schiphol.nl/en/at-schiphol/services/pharmacy/)
- **M gates from all four spots (4).** The overview groups H/M. The numbered M1–M7 pins belong to Lounge 4, while H1–H7 belong to the Lounges 2/3 area. Schiphol's published check-in allocation rules list M as Schengen. The airside paths examined for M1 led out through Arrivals and back through security. The app gives access advice and stops at the security boundary. [Combined H/M pin](https://www.schiphol.nl/en/airport-maps/?location=ijWqkVRbTqow8siK0swe2) · [M1](https://www.schiphol.nl/en/airport-maps/?location=1Y32CTZhfukEiaeuSSmKe8) · [Schiphol check-in allocation, section 3.2(A)](https://www.schiphol.nl/en/download/b2b/1540981683/4gvEqPflhKE4CAoggcA8U2.pdf)
- **Other security or passport boundaries (37).** These cover gates and airside facilities from Arrivals 2, landside facilities from any airside spot, and destinations across the Lounge 1 / Lounges 2–3 passport boundary. The answer identifies the checkpoint or advises asking staff before leaving the secure area. D58 and numbers outside the two published D ranges have no pier assignment in the assistant. [Schiphol lounge and gate ranges](https://www.schiphol.nl/en/services/schiphol-lounges/) · [Passport checks between lounges](https://www.schiphol.nl/en/blog/why-isnt-my-passport-always-checked-at-schiphol/)
