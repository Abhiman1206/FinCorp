from __future__ import annotations

import asyncio
import csv
from pathlib import Path

from geoalchemy2 import WKTElement
from sqlalchemy.dialects.postgresql import insert

from fincorp_engine.db.engine import dispose_engine, get_engine, init_engine
from fincorp_engine.models.poi import PointOfInterest


async def seed_poi() -> None:
    init_engine()
    engine = get_engine()

    csv_path = Path("data/reference/poi.csv")
    with csv_path.open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    payload = []
    for row in rows:
        longitude = float(row["longitude"])
        latitude = float(row["latitude"])
        payload.append(
            {
                "name": row["name"],
                "city": row["city"],
                "poi_type": row["poi_type"],
                "location": WKTElement(f"POINT({longitude} {latitude})", srid=4326),
                "source": row["source"],
            }
        )

    async with engine.begin() as connection:
        stmt = insert(PointOfInterest).values(payload)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_poi_name_city_type",
            set_={
                "location": stmt.excluded.location,
                "source": stmt.excluded.source,
            },
        )
        await connection.execute(stmt)

    await dispose_engine()
    print(f"Seeded {len(payload)} POI records")


if __name__ == "__main__":
    asyncio.run(seed_poi())
