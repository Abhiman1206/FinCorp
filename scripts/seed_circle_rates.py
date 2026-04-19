from __future__ import annotations

import asyncio
import csv
from datetime import date
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert

from fincorp_engine.db.engine import dispose_engine, get_engine, init_engine
from fincorp_engine.models.circle_rate import CircleRate


async def seed_circle_rates() -> None:
    init_engine()
    engine = get_engine()

    csv_path = Path("data/reference/circle_rates.csv")
    with csv_path.open("r", encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))

    payload = [
        {
            "zone_id": row["zone_id"],
            "city": row["city"],
            "state": row["state"],
            "property_type": row["property_type"],
            "rate_psf": float(row["rate_psf"]),
            "snapshot_date": date.fromisoformat(row["snapshot_date"]),
            "source": row["source"],
        }
        for row in rows
    ]

    async with engine.begin() as connection:
        stmt = insert(CircleRate).values(payload)
        stmt = stmt.on_conflict_do_update(
            constraint="uq_circle_rate_snapshot",
            set_={
                "rate_psf": stmt.excluded.rate_psf,
                "source": stmt.excluded.source,
            },
        )
        await connection.execute(stmt)

    await dispose_engine()
    print(f"Seeded {len(payload)} circle rate records")


if __name__ == "__main__":
    asyncio.run(seed_circle_rates())
