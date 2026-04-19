from datetime import datetime

from geoalchemy2 import Geometry
from sqlalchemy import DateTime, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from fincorp_engine.models.base import Base


class PointOfInterest(Base):
    __tablename__ = "poi"
    __table_args__ = (UniqueConstraint("name", "city", "poi_type", name="uq_poi_name_city_type"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    city: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    poi_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    location = mapped_column(Geometry("POINT", srid=4326), nullable=False)
    source: Mapped[str] = mapped_column(String(128), nullable=False, default="osm")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
