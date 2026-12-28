"""CLI script to seed initial eco-friendly categories and products."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import close_mongo_connection, connect_to_mongo
from app.services.seed_service import seed_initial_catalog


async def main():
    await connect_to_mongo()
    result = await seed_initial_catalog()
    print(f"Seed complete: {result}")
    await close_mongo_connection()


if __name__ == "__main__":
    asyncio.run(main())
