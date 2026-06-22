"""
One-time script to create all database tables.

Run from the backend/ directory:
    cd backend
    python init_db.py
"""
import asyncio
import os

import models  # must import before create_all_tables so tables register on Base.metadata
from database import Base, create_all_tables, engine


async def main() -> None:
    db_url = str(engine.url)
    db_path = db_url.replace("sqlite+aiosqlite:///", "")
    print(f"Database URL : {db_url}")
    print(f"Resolved path: {os.path.abspath(db_path)}")
    print(f"Tables found in metadata: {list(Base.metadata.tables.keys())}")

    await create_all_tables()
    print("create_all_tables() complete.")

    # Verify by querying sqlite_master directly.
    import aiosqlite
    abs_path = os.path.abspath(db_path)
    async with aiosqlite.connect(abs_path) as db:
        cur = await db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        rows = await cur.fetchall()
        created = [r[0] for r in rows]

    if created:
        print(f"Tables in file : {created}")
        print("Database initialised successfully.")
    else:
        print("ERROR: No tables found in the database file after create_all_tables().")
        print("Check that you are running this script from the backend/ directory.")


if __name__ == "__main__":
    asyncio.run(main())
