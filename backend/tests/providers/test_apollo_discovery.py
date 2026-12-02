"""Phase 2: Apollo discovery adapter (search only). Synthetic responses only, no network."""
import pytest

from app.providers.apollo_adapter import ApolloAdapter, ProviderDisabled, BudgetExceeded
from app.providers.base import DiscoveryStatus
from app.providers.usage_tracker import UsageTracker


class FakeTransport:
    """Records calls; never touches the network."""

    def __init__(self, people=None):
        self.calls = []
        self.people = people or []

    def post(self, path, *, json, headers):
        self.calls.append((path, json))
        return {"people": self.people, "pagination": {"total_entries": len(self.people)}}


SYNTH_PERSON = {"id": "synth-001", "first_name": "Synthetic", "last_name": "Person",
                "title": "Founder", "organization": {"name": "Synthetic Co"},
                "email": "should-be-dropped@example.test", "phone_numbers": [{"raw_number": "000"}]}


def test_adapter_disabled_by_default_makes_no_call():
    t = FakeTransport([SYNTH_PERSON])
    a = ApolloAdapter(transport=t, api_key="k", enabled=False, tracker=UsageTracker(monthly_budget=100))
    with pytest.raises(ProviderDisabled):
        a.search_people({"titles": ["Founder"]})
    assert t.calls == []


def test_search_returns_discovered_only_and_strips_contact_fields():
    t = FakeTransport([SYNTH_PERSON])
    a = ApolloAdapter(transport=t, api_key="k", enabled=True, tracker=UsageTracker(monthly_budget=100))
    out = a.search_people({"titles": ["Founder"], "locations": ["Indonesia"]}, page=1)
    assert len(out) == 1
    rec = out[0]
    assert rec.status == DiscoveryStatus.DISCOVERED
    assert rec.status != "CONTACTABLE"
    assert rec.email is None and rec.phone is None
    assert rec.source == "apollo" and rec.provenance["provider"] == "apollo"


def test_enrich_is_not_implemented_in_phase2():
    a = ApolloAdapter(transport=FakeTransport(), api_key="k", enabled=True, tracker=UsageTracker(monthly_budget=100))
    assert not hasattr(a, "enrich_person") or a.enrich_person is None


def test_budget_blocks_before_call_at_100_percent():
    t = FakeTransport([SYNTH_PERSON])
    tr = UsageTracker(monthly_budget=1)
    tr.record("apollo", "search_people", credits=1)
    a = ApolloAdapter(transport=t, api_key="k", enabled=True, tracker=tr)
    with pytest.raises(BudgetExceeded):
        a.search_people({"titles": ["Founder"]})
    assert t.calls == []


def test_usage_alerts_at_70_85_100():
    tr = UsageTracker(monthly_budget=100)
    tr.record("apollo", "search_people", credits=70)
    assert tr.alerts() == [70]
    tr.record("apollo", "search_people", credits=15)
    assert tr.alerts() == [70, 85]
    tr.record("apollo", "search_people", credits=15)
    assert tr.alerts() == [70, 85, 100]


def test_per_search_page_limit_enforced():
    a = ApolloAdapter(transport=FakeTransport([SYNTH_PERSON]), api_key="k", enabled=True,
                      tracker=UsageTracker(monthly_budget=100), max_pages_per_search=2)
    with pytest.raises(ValueError):
        a.search_people({"titles": ["Founder"]}, page=3)
