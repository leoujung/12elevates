"""Follow-up consent gate on top of production baseline 607a92c (Steps A-C).

Consent Item 3 (follow-up) is separate from matching consent. Fails closed.
Synthetic data only.
"""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.models.core import Base, ConsentRecord, Member, Organization, Prospect
from app.services.prospects import follow_up_allowed, ingest_prospect


@pytest.fixture()
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    org = Organization(name="12ELEVATE test org")
    session.add(org)
    session.flush()
    session.add_all([
        Member(id="member-andi", organization_id=org.id, email="andi@example.test", display_name="Andi"),
        Member(id="member-budi", organization_id=org.id, email="budi@example.test", display_name="Budi"),
    ])
    session.commit()
    yield session
    session.close()


def _new(db, *, follow_up=False):
    return ingest_prospect(db, owner_member_id="member-andi", name="Prospek", source="referral",
                           consent_purpose="matching_customer", consent_granted=True,
                           follow_up_granted=follow_up)


def test_default_has_no_follow_up_consent(db):
    p = _new(db)
    assert follow_up_allowed(db, member_id="member-andi", prospect_id=p.id) is False


def test_explicit_follow_up_grant_is_recorded_separately(db):
    p = _new(db, follow_up=True)
    fu = db.query(ConsentRecord).filter_by(prospect_id=p.id, purpose="follow_up").all()
    assert len(fu) == 1 and fu[0].granted is True
    assert follow_up_allowed(db, member_id="member-andi", prospect_id=p.id) is True


def test_other_member_cannot_use_gate(db):
    p = _new(db, follow_up=True)
    assert follow_up_allowed(db, member_id="member-budi", prospect_id=p.id) is False


def test_latest_denial_overrides_earlier_grant(db):
    from datetime import datetime, timedelta, timezone
    p = _new(db, follow_up=True)
    db.add(ConsentRecord(prospect_id=p.id, purpose="follow_up", granted=False,
                         recorded_at=datetime.now(timezone.utc) + timedelta(minutes=5)))
    db.commit()
    assert follow_up_allowed(db, member_id="member-andi", prospect_id=p.id) is False
