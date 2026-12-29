import asyncio
from sqlalchemy import text
from sql_things.db import async_session, engine

async def main():
	try:
		async with async_session() as session:
			result = await session.execute(text("SELECT 1"))
			print("Результат:", result.scalar())

	except Exception:
		import traceback
		traceback.print_exc()

	finally:
		await engine.dispose()

asyncio.run(main())