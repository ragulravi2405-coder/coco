"""CLI script to securely create an Admin user in MongoDB.

Usage:
    python scripts/create_admin.py --username admin --password YourStrongPassword123!
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import close_mongo_connection, connect_to_mongo, get_database
from app.models.collections import ADMINS_COLLECTION, utc_now
from app.utils.security import hash_password


async def create_admin(username: str, password: str, role: str = "admin"):
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return

    await connect_to_mongo()
    db = get_database()
    clean_user = username.strip().lower()
    existing = await db[ADMINS_COLLECTION].find_one({"username": clean_user})
    if existing:
        print(f"Admin user '{clean_user}' already exists.")
        await close_mongo_connection()
        return

    await db[ADMINS_COLLECTION].insert_one(
        {
            "username": clean_user,
            "password_hash": hash_password(password),
            "role": role,
            "is_active": True,
            "created_at": utc_now(),
            "last_login": None,
        }
    )
    print(f"Admin user '{clean_user}' created successfully.")
    await close_mongo_connection()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create an EcoStore Admin account.")
    parser.add_argument("--username", required=True, help="Admin username")
    parser.add_argument("--password", required=True, help="Admin password (min 8 chars)")
    parser.add_argument("--role", default="admin", help="Admin role (default: admin)")
    args = parser.parse_args()
    asyncio.run(create_admin(args.username, args.password, args.role))
