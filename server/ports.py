"""What the core needs from the outside world. Government adapters (Kutumba, official Bhoomi, e-Janma) plug in here later."""
from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Place:
    village: str
    dist: str
    taluk: str
    hobli: str
    vlg: str
    lgd: str
    place_name: str = ""

    @property
    def code(self):
        return f"{self.lgd}_{self.vlg}"


@dataclass
class LandResult:
    found: bool
    owners: list = field(default_factory=list)
    hissa: str | None = None
    need_hissa: list = field(default_factory=list)
    website_down: bool = False
    info: dict = field(default_factory=dict)   # surnoc, ongoing_mutation, source


class SurveyIndex(Protocol):
    def locate(self, village: str, survey: str) -> list[Place]: ...


class LandRecords(Protocol):
    def lookup(self, place: Place, survey: str, hissa: str | None, hint_owner: str | None = None) -> LandResult: ...


class RevenueChecks(Protocol):
    def blockers(self, place: Place, survey: str) -> list[dict]: ...
    def mutations(self, place: Place, survey: str) -> list[dict]: ...


class Messaging(Protocol):
    def send_text(self, to: str, text: str) -> None: ...
    def send_file(self, to: str, data: bytes, mime: str, filename: str) -> None: ...


@dataclass
class Adapters:
    survey_index: SurveyIndex
    land: LandRecords
    revenue: RevenueChecks
    messaging: Messaging
