"""Apollo People Search adapter. Search only: no enrichment, no contact fields, disabled by default.

Endpoint path and credit cost must be verified against Apollo's current docs before enabling
against the live API. Tests use a fake transport and never reach the network.
"""
from app.providers.base import DiscoveryRecord, DiscoveryStatus, ProviderBase
from app.providers.usage_tracker import UsageTracker

PEOPLE_SEARCH_PATH = "/api/v1/mixed_people/api_search"  # from prior search; re-verify before enabling
SEARCH_CREDITS_PER_PAGE = 0  # search is documented as free of credits; re-verify before enabling


class ProviderDisabled(RuntimeError):
    pass


class BudgetExceeded(RuntimeError):
    pass


class ApolloAdapter(ProviderBase):
    name = "apollo"

    def __init__(self, *, transport, api_key: str, enabled: bool, tracker: UsageTracker,
                 max_pages_per_search: int = 5):
        self.transport = transport
        self.api_key = api_key
        self.enabled = enabled
        self.tracker = tracker
        self.max_pages_per_search = max_pages_per_search

    def _guard(self, page: int) -> None:
        if not self.enabled:
            raise ProviderDisabled("apollo adapter is disabled")
        if page < 1 or page > self.max_pages_per_search:
            raise ValueError(f"page must be 1..{self.max_pages_per_search}")
        if not self.tracker.can_spend(SEARCH_CREDITS_PER_PAGE):
            raise BudgetExceeded("apollo budget exhausted or not configured")

    def search_people(self, criteria: dict, page: int = 1) -> list:
        self._guard(page)
        body = {**criteria, "page": page, "per_page": 25}
        resp = self.transport.post(PEOPLE_SEARCH_PATH, json=body,
                                   headers={"x-api-key": self.api_key})
        self.tracker.record(self.name, "search_people", SEARCH_CREDITS_PER_PAGE)
        out = []
        for p in resp.get("people", []):
            org = (p.get("organization") or {}).get("name")
            out.append(DiscoveryRecord(
                source=self.name,
                external_id=str(p.get("id")) if p.get("id") else None,
                full_name=" ".join(x for x in [p.get("first_name"), p.get("last_name")] if x) or None,
                title=p.get("title"),
                company=org,
                status=DiscoveryStatus.DISCOVERED,
                email=None,   # search never returns contact data into our store
                phone=None,
                provenance={"provider": self.name, "operation": "search_people", "page": page},
            ))
        return out

    # enrich_person / enrich_company are intentionally NOT implemented in Phase 2.
