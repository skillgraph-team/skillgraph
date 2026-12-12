"""Usage numbers without tracking people (M16.8): one row per day and event with a count.
No user id, address, device or anything else that could name a person, by design.
"""

from datetime import date

from sqlalchemy import Date, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.models._columns import one_of
from app.db.values import UsageEvent


class UsageCount(Base):
    __tablename__ = "usage_counts"
    __table_args__ = (one_of("event", UsageEvent),)

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    event: Mapped[str] = mapped_column(String(30), primary_key=True)
    count: Mapped[int] = mapped_column(server_default="0")
