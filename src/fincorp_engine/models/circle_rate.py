from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from fincorp_engine.models.base import Base


class CircleRate(Base):
    __tablename__ = "circle_rate"
    __table_args__ = (
        UniqueConstraint(
            "zone_id",
            "property_type",
            "snapshot_date",
            name="uq_circle_rate_snapshot",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    zone_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(64), nullable=False)
    property_type: Mapped[str] = mapped_column(String(32), nullable=False)
    rate_psf: Mapped[float] = mapped_column(Float, nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="state_sro")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
