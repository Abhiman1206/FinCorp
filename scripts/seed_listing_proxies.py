from __future__ import annotations

import asyncio
import csv
from datetime import date
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from fincorp_engine.db.engine import dispose_engine, get_engine, init_engine
from fincorp_engine.models.listing_proxy import ListingProxy


async def seed_listing_proxies() -> None:
    init_engine()
    engine = get_engine()

    csv_path = Path("data/reference/listing_proxies.csv")
    with csv_path.open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    payload = [
        {
            "zone_id": row["zone_id"],
            "city": row["city"],
            "listing_density_score": float(row["listing_density_score"]),
            "absorption_proxy": float(row["absorption_proxy"]),
            "price_to_asking_ratio": float(row["price_to_asking_ratio"]),
            "active_listings_count": int(row["active_listings_count"]),
            "snapshot_date": date.fromisoformat(row["snapshot_date"]),
            "source": row["source"],
        }
        for row in rows
    ]

    async with engine.begin() as connection:
        stmt = insert(ListingProxy).values(payload)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_listing_proxy_snapshot",
            set_={
                "listing_density_score": stmt.excluded.listing_density_score,
                "absorption_proxy": stmt.excluded.absorption_proxy,
                "price_to_asking_ratio": stmt.excluded.price_to_asking_ratio,
                "active_listings_count": stmt.excluded.active_listings_count,
                "source": stmt.excluded.source,
            },
        )
        await connection.execute(stmt)

    await dispose_engine()
    print(f"Seeded {len(payload)} listing proxy records")


if __name__ == "__main__":
    asyncio.run(seed_listing_proxies())
