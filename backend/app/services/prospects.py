"""Core service: owner-scoped prospect access and consent-gated ingestion.

Rules enforced here (Architecture Map v1.0 Section 6 and 17):
- Every read/write of a prospect is scoped to the owning member.
- A prospect is not stored without a recorded consent for the stated purpose.
- Every write is audit-logged.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.core import AuditLog, ConsentRecord, Prospect


class ConsentRequired(Exception):
    pass


def ingest_prospect(db: Session, *, owner_member_id: str, name: str, source: str,
                    consent_purpose: str | None, consent_granted: bool,
                    whatsapp: str | None = None, email: str | None = None,
                    commit: bool = True, follow_up_granted: bool = False) -> Prospect:
    if not consent_purpose or not consent_granted:
        raise ConsentRequired("prospect cannot be stored without recorded consent")

    prospect = Prospect(owner_member_id=owner_member_id, name=name, source=source,
                        whatsapp=whatsapp, email=email)
    db.add(prospect)
    db.flush()
    db.add(ConsentRecord(prospect_id=prospect.id, purpose=consent_purpose, granted=True))
    # Consent Item 3 (follow-up) is separate. Written only when explicitly given; default is never a grant.
    if follow_up_granted:
        db.add(ConsentRecord(prospect_id=prospect.id, purpose="follow_up", granted=True))
    db.add(AuditLog(actor_member_id=owner_member_id, action="prospect.created", target=prospect.id))
    if commit:
        db.commit()
    return prospect


def get_prospect_for_member(db: Session, *, member_id: str, prospect_id: str) -> Prospect | None:
    """Returns the prospect only if it belongs to member_id. Otherwise None (never leaks existence)."""
    stmt = select(Prospect).where(Prospect.id == prospect_id, Prospect.owner_member_id == member_id)
    return db.execute(stmt).scalar_one_or_none()


def follow_up_allowed(db: Session, *, member_id: str, prospect_id: str) -> bool:
    """Read-only follow-up gate (Consent Item 3). Fails closed.

    True only if the prospect belongs to member_id AND the latest consent_records row
    for purpose 'follow_up' is granted. Matching consent never counts here.
    """
    owned = db.execute(select(Prospect.id).where(
        Prospect.id == prospect_id, Prospect.owner_member_id == member_id)).scalar_one_or_none()
    if owned is None:
        return False
    latest = db.execute(
        select(ConsentRecord).where(ConsentRecord.prospect_id == prospect_id,
                                    ConsentRecord.purpose == "follow_up")
        .order_by(ConsentRecord.recorded_at.desc())
    ).scalars().first()
    return latest is not None and latest.granted is True


def list_prospects_for_member(db: Session, *, member_id: str) -> list[Prospect]:
    stmt = select(Prospect).where(Prospect.owner_member_id == member_id).order_by(Prospect.created_at)
    return list(db.execute(stmt).scalars())
