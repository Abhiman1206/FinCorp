from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from fincorp_engine.models.base import Base


class ListingProxy(Base):
    __tablename__ = "listing_proxy"
    __table_args__ = (
        UniqueConstraint("zone_id", "city", "snapshot_date", name="uq_listing_proxy_snapshot"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    zone_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    city: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    listing_density_score: Mapped[float] = mapped_column(Float, nullable=False)
    absorption_proxy: Mapped[float] = mapped_column(Float, nullable=False)
    price_to_asking_ratio: Mapped[float] = mapped_column(Float, nullable=False)
    active_listings_count: Mapped[int] = mapped_column(nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="listing_snapshot")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
