"""Shared data types: facts, sources, answers and intents."""

import dataclasses
from dataclasses import dataclass, field

# Kinds of facts. The UI styles each kind differently.
INFO = "info"
ACTION = "action"
RIGHT = "right"
UNCERTAINTY = "uncertainty"


@dataclass(frozen=True)
class Source:
    """Where a fact comes from.

    Attributes:
        id: Identifier shared by all facts from this source.
        title: Human-readable name shown next to the answer.
        url: Link to the source.
        fetched_at: ISO time the data was fetched; None for static
            texts.
    """

    id: str
    title: str
    url: str
    fetched_at: str | None = None


@dataclass(frozen=True)
class Fact:
    """One verifiable statement shown to the passenger.

    Attributes:
        text: The statement, in English.
        source_id: Id of the Source the statement comes from.
        kind: One of INFO, ACTION, RIGHT or UNCERTAINTY.
    """

    text: str
    source_id: str
    kind: str = INFO


@dataclass(frozen=True)
class MapLink:
    """A place on the official Schiphol airport map.

    Attributes:
        key: Destination id shared by the map and route catalogs.
        name: The place, e.g. "Lost & Found".
        url: The place on schiphol.nl/en/airport-maps/.
        level: The floor on the map, from -1 to 3.
        zone: The departure area, or landside before security.
        sign: The signs to follow, if our source names them.
    """

    name: str
    url: str
    level: int | None = None
    zone: str | None = None
    sign: str | None = None
    key: str = ""

    @property
    def label(self) -> str:
        """The button text: the name and, if known, the level."""
        return self.name if self.level is None else f"{self.name}, level {self.level}"


@dataclass
class Answer:
    """An answer built from facts; every fact has a registered source.

    Attributes:
        headline: One-line summary shown above the facts.
        data_mode: Freshness of the flight data: live, stale,
            snapshot or none.
        facts: The statements, in display order.
        sources: The sources of the facts, keyed by Source.id.
        map_links: Places from the facts on the official airport map.
        route_step_count: Leading facts shown together as directions.
    """

    headline: str = ""
    data_mode: str = "live"
    facts: list[Fact] = field(default_factory=list)
    sources: dict[str, Source] = field(default_factory=dict)
    map_links: list[MapLink] = field(default_factory=list)
    route_step_count: int = 0

    def add(self, text: str, source: Source, kind: str = INFO, *, first: bool = False) -> None:
        """Adds a fact last, or first, and registers its source."""
        self.facts.insert(0 if first else len(self.facts), Fact(text, source.id, kind))
        self.sources[source.id] = source

    def add_map_link(self, link: MapLink) -> None:
        """Adds a map link once, even if many facts name the place."""
        if link not in self.map_links:
            self.map_links.append(link)

    def to_dict(self) -> dict:
        """Returns the JSON shape the chat page expects."""
        data: dict = {
            "headline": self.headline,
            "facts": [dataclasses.asdict(fact) for fact in self.facts],
            "sources": [dataclasses.asdict(source) for source in self.sources.values()],
            "data_mode": self.data_mode,
        }
        if self.map_links:
            data["map_links"] = [{"name": link.label, "url": link.url} for link in self.map_links]
        if self.route_step_count:
            data["route_step_count"] = self.route_step_count
        return data


@dataclass
class Intent:
    """What the passenger asks about.

    Attributes:
        topics: Recognised topics, e.g. ["cancelled", "rights"].
        flight: Flight number mentioned or remembered, if any.
        kb_entries: Ids of the knowledge base entries that answer the
            question directly (one, or two of the same topic).
    """

    topics: list[str]
    flight: str | None = None
    kb_entries: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        """Returns the JSON shape of the API's "parsed" field."""
        data: dict = {"flight": self.flight, "topics": self.topics}
        if self.kb_entries:
            data["kb_entries"] = list(self.kb_entries)
        return data
