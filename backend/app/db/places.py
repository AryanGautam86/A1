"""Places the user has named, such as home or office."""

from uuid import UUID

import asyncpg

from app.connectors.maps.osm import Place


class PlaceStore:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID):
        self.pool = pool
        self.user_id = user_id

    async def get(self, label: str) -> Place | None:
        row = await self.pool.fetchrow(
            "SELECT place_id, name, latitude, longitude FROM saved_places "
            "WHERE user_id = $1 AND label = $2 AND latitude IS NOT NULL",
            self.user_id, label.strip().lower(),
        )
        if row is None:
            return None
        return Place(row["place_id"], row["name"], "", row["latitude"], row["longitude"])

    async def save(self, label: str, place: Place) -> None:
        await self.pool.execute(
            "INSERT INTO saved_places (user_id, label, place_id, name, latitude, longitude) "
            "VALUES ($1, $2, $3, $4, $5, $6) ON CONFLICT (user_id, label) DO UPDATE SET "
            "place_id = excluded.place_id, name = excluded.name, "
            "latitude = excluded.latitude, longitude = excluded.longitude",
            self.user_id, label.strip().lower(), place.id, place.name,
            place.latitude, place.longitude,
        )
