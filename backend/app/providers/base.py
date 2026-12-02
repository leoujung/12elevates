"""Normalized provider contract (Phase 2). No provider holds contact data at discovery time."""
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


class DiscoveryStatus(str, Enum):
    DISCOVERED = "DISCOVERED"      # found by search; never implies consent or contactability
    ENRICHED = "ENRICHED"          # reserved; enrichment is not active in Phase 2
    CONTACTABLE = "CONTACTABLE"    # reserved; only after explicit consent gate (not set by adapters)


@dataclass
class DiscoveryRecord:
    source: str
    external_id: Optional[str]
    full_name: Optional[str]
    title: Optional[str]
    company: Optional[str]
    status: DiscoveryStatus = DiscoveryStatus.DISCOVERED
    email: Optional[str] = None      # always None from search adapters
    phone: Optional[str] = None      # always None from search adapters
    provenance: dict = field(default_factory=dict)
    raw_ref: Optional[str] = None


class ProviderBase:
    name = "base"

    def search_people(self, criteria: dict, page: int = 1) -> list:
        raise NotImplementedError

    def search_companies(self, criteria: dict, page: int = 1) -> list:
        raise NotImplementedError

    def get_usage(self) -> dict:
        raise NotImplementedError

    def validate_credentials(self) -> bool:
        raise NotImplementedError
