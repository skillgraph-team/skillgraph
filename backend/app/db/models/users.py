"""Users and what they tell us about themselves: account, profile, education,
experience and manually entered projects (M3.1, M3.3).

Deleting a user deletes their profile, which deletes its education, experience and
projects (ON DELETE CASCADE all the way down).
"""

import uuid
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import created_at, one_of, updated_at, user_ref, uuid_pk
from app.db.values import Language, Plan, SharingLevel


class User(Base):
    """A login. `preferred_language` is the interface and explanation language (D-012)."""

    __tablename__ = "users"
    __table_args__ = (
        one_of("preferred_language", Language),
        one_of("plan", Plan),
        # Emails are stored lowercase, so the unique rule also catches "A@x.com" vs "a@x.com".
        CheckConstraint("email = lower(email)", name="email_lowercase"),
    )

    id: Mapped[uuid_pk]
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str]
    preferred_language: Mapped[str] = mapped_column(String(2), server_default="en")
    is_platform_admin: Mapped[bool] = mapped_column(server_default="false")
    plan: Mapped[str] = mapped_column(String(10), server_default="free")
    """`free` or `premium` (M16.1, D-027); the limits are in app/services/plans.py."""
    plan_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """When premium from an activation code ends (M16.3); after it, the plan counts as free."""
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """When the owner proved the address is theirs (a verification or reset link, M13.9).
    Until then it gets only verification and reset emails."""

    @property
    def email_verified(self) -> bool:
        return self.email_verified_at is not None

    """D-023: verifies organizations, reads the audit log. Set only by
    `python -m app.auth.admins`, never through the API."""
    created_at: Mapped[created_at]
    updated_at: Mapped[updated_at]


class Profile(Base):
    """One per user. Consents live here: GitHub (M3.9; import refuses while it is empty),
    and sharing with employers (M14.2, D-025): `sharing_level` (`hidden` by default) and
    `sharing_consent_at`, the time the student agreed, empty while hidden."""

    __tablename__ = "profiles"
    __table_args__ = (one_of("sharing_level", SharingLevel),)

    id: Mapped[uuid_pk]
    user_id: Mapped[user_ref] = mapped_column(unique=True)
    display_name: Mapped[str | None]
    headline: Mapped[str | None]
    github_username: Mapped[str | None] = mapped_column(String(39))
    github_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    portfolio_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """When the user agreed that we read their portfolio website (M12.4)."""
    resync_enabled: Mapped[bool] = mapped_column(default=True, server_default="true")
    """Weekly re-import and rebuild (M12.6, D-044); the user can turn it off."""
    sharing_level: Mapped[str] = mapped_column(
        String(30), default="hidden", server_default="hidden"
    )
    sharing_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    """The student agreed that organizations confirming a skill may see their self-test
    attempts (M11.12, D-040); empty: never shown."""
    match_alerts: Mapped[bool] = mapped_column(default=True, server_default="true")
    """In-app notifications of strong new matches (M13.10); on by default."""
    weekly_digest: Mapped[bool] = mapped_column(default=False, server_default="false")
    """A weekly email of them (M13.10); off until the student turns it on."""
    digest_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    """For the unsubscribe link in digests (works without logging in)."""
    created_at: Mapped[created_at]
    updated_at: Mapped[updated_at]


class Education(Base):
    """A degree or programme the user entered. `position` orders the list on screen."""

    __tablename__ = "education"

    id: Mapped[uuid_pk]
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    institution: Mapped[str]
    degree: Mapped[str | None]
    field_of_study: Mapped[str | None]
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[created_at]
    updated_at: Mapped[updated_at]


class Experience(Base):
    """A job, internship or volunteering entry the user entered."""

    __tablename__ = "experience"

    id: Mapped[uuid_pk]
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    organization: Mapped[str]
    role: Mapped[str | None]
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[created_at]
    updated_at: Mapped[updated_at]


class ManualProject(Base):
    """A project the user described in the app. Its evidence comes through a `sources`
    row of kind `manual_project` that points back here."""

    __tablename__ = "manual_projects"

    id: Mapped[uuid_pk]
    profile_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("profiles.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str]
    description: Mapped[str] = mapped_column(Text)
    url: Mapped[str | None]
    position: Mapped[int] = mapped_column(server_default="0")
    created_at: Mapped[created_at]
    updated_at: Mapped[updated_at]
