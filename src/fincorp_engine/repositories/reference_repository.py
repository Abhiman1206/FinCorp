from datetime import date

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from fincorp_engine.models.circle_rate import CircleRate
from fincorp_engine.models.listing_proxy import ListingProxy
from fincorp_engine.models.poi import PointOfInterest


class ReferenceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_circle_rate(
        self,
        zone_id: str,
        property_type: str,
        snapshot_date: date,
    ) -> CircleRate | None:
        stmt = select(CircleRate).where(
            CircleRate.zone_id == zone_id,
            CircleRate.property_type == property_type,
            CircleRate.snapshot_date == snapshot_date,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def has_poi_for_city(self, city: str) -> bool:
        stmt = select(PointOfInterest.id).where(PointOfInterest.city == city).limit(1)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def list_circle_rates_for_city(
        self,
        city: str,
        property_type: str,
        snapshot_date: date,
    ) -> list[CircleRate]:
        stmt = (
            select(CircleRate)
            .where(
                CircleRate.city == city,
                CircleRate.property_type == property_type,
                CircleRate.snapshot_date == snapshot_date,
            )
            .order_by(CircleRate.zone_id.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_listing_proxies_for_city(self, city: str, snapshot_date: date) -> list:
        stmt = (
            select(ListingProxy)
            .where(
                ListingProxy.city == city,
                ListingProxy.snapshot_date == snapshot_date,
            )
            .order_by(ListingProxy.zone_id.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def get_min_poi_distance_meters(
        self,
        lat: float,
        lng: float,
        city: str,
        poi_type: str,
    ) -> float | None:
        stmt = text(
            """
            SELECT MIN(
                ST_DistanceSphere(
                    location,
                    ST_SetSRID(ST_MakePoint(:lng, :lat), 4326)
                )
            ) AS distance_m
            FROM poi
            WHERE city = :city
              AND poi_type = :poi_type
            """
        )
        result = await self._session.execute(
            stmt,
            {
                "lat": lat,
                "lng": lng,
                "city": city,
                "poi_type": poi_type,
            },
        )
        distance_m = result.scalar_one_or_none()
        if distance_m is None:
            return None
        return float(distance_m)
