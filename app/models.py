"""Data types shared by the chat pipeline: facts, sources, answers, intents."""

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
        fetched_at: ISO time the data was fetched; None for static texts.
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


@dataclass
class Answer:
    """An answer built only from facts; every fact has a registered source.

    Attributes:
        headline: One-line summary shown above the facts.
        data_mode: Freshness of the flight data: live, stale, snapshot or none.
        facts: The statements, in display order.
        sources: The sources of the facts, keyed by Source.id.
    """

    headline: str = ""
    data_mode: str = "live"
    facts: list[Fact] = field(default_factory=list)
    sources: dict[str, Source] = field(default_factory=dict)

    def add(self, text: str, source: Source, kind: str = INFO) -> None:
        """Appends a fact and registers its source."""
        self.facts.append(Fact(text, source.id, kind))
        self.sources[source.id] = source

    def to_dict(self) -> dict:
        """Returns the JSON shape the chat page expects."""
        return {
            "headline": self.headline,
            "facts": [dataclasses.asdict(fact) for fact in self.facts],
            "sources": [dataclasses.asdict(source) for source in self.sources.values()],
            "data_mode": self.data_mode,
        }


@dataclass
class Intent:
    """What the passenger asks about.

    Attributes:
        topics: Recognised topics, e.g. ["cancelled", "reduced_mobility"].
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
