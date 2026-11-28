from dataclasses import dataclass, field


@dataclass
class Source:
    id: str
    title: str
    url: str
    fetched_at: str | None = None  # ISO time the data was fetched; None for static texts


@dataclass
class Fact:
    """One verifiable statement. Every line shown to the passenger must come from a Fact."""

    text: str
    source_id: str
    kind: str = "info"  # info | action | right | uncertainty


@dataclass
class Answer:
    headline: str
    facts: list[Fact] = field(default_factory=list)
    sources: dict[str, Source] = field(default_factory=dict)
    data_mode: str = "live"  # live | snapshot | stale | none

    def add(self, fact: Fact, source: Source) -> None:
        self.facts.append(fact)
        self.sources[source.id] = source

    def to_dict(self) -> dict:
        return {
            "headline": self.headline,
            "facts": [f.__dict__ for f in self.facts],
            "sources": [s.__dict__ for s in self.sources.values()],
            "data_mode": self.data_mode,
        }
