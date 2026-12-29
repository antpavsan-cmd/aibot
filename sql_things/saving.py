from sqlalchemy import insert
from sql_things.db import async_session
from sql_things.model import Message, Thread
from datetime import datetime, timezone

async def save_thread(name, id):
	async with async_session() as session:
		thread = await session.get(Thread, id)

		if thread:
			print(f"FOUND: {thread.thread_id}, old title: {thread.title}")
			thread.title = name
			print(f"NEW TITLE: {thread.title}")
		else:
			print(f"NOT FOUND: {id}")
			thread = Thread(thread_id=id, title=name)
			session.add(thread)

		await session.commit()
		print("COMMIT OK")

		await session.refresh(thread)
		print(f"DB TITLE: {thread.title}")
async def delete_thread(id):
	async with async_session() as session:
		thread = await session.get(Thread, id)
		if thread:
			await session.delete(thread)
			await session.commit()
			print("Thread deleted successfully")
		else:
			print(f"Thread not found: {id}")


async def save_message(thread_id, content, role, meta=None):
	async with async_session() as session:
		message = Message(thread_id=thread_id, content=content, role=role, created_at=datetime.now(timezone.utc), meta=meta)
		session.add(message)
		await session.commit()