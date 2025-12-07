#!/usr/bin/env python3
"""Simple migration runner to apply SQL file to Postgres using asyncpg."""
import os
import asyncio
import asyncpg

SQL_FILE = os.path.join(os.path.dirname(__file__), '..', 'deploy', 'postgres_init.sql')
DATABASE_URL = os.environ.get('DATABASE_URL', 'postgresql://busticket:change_me_strong_password@postgres:5432/busticket_db')

async def apply():
    content = open(SQL_FILE, 'r').read()
    conn = await asyncpg.connect(DATABASE_URL)
    try:
        await conn.execute(content)
        print('Migrations applied')
    finally:
        await conn.close()

if __name__ == '__main__':
    asyncio.run(apply())
