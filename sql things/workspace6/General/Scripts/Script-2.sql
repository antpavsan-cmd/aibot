CREATE DATABASE aibot

create table threads (
	thread_id BIGINT primary key ,
	title TEXT not null,
	created_at TIMESTAMPTZ not null default NOW()
)

SELECT * FROM threads

create table messages (
	id bigserial primary key,
	thread_id bigint not null references threads(thread_id) on delete cascade,
	content text not null,
	role text not null check (role in ('user', 'assistant')),
	created_at timestamptz not null default NOW(),
	metadata jsonb not null default '{}'::jsonb
)

select * from messages

create table summaries (
	sum_id bigserial primary key,
	thread_id bigint not null unique references threads(thread_id) on delete cascade,
	content text not null,
	created_at timestamptz not null default NOW(),
	last_updated timestamptz not null default NOW()
)

select * from summaries

create table global_memories (
	fact_id bigserial primary key,
	category text not null,
	content text not null,
	created_at timestamptz not null default NOW(),
	updated_at timestamptz not null default NOW(),
	is_active boolean not null default true,
	metadata jsonb not null default '{}'::jsonb
)

select * from global_memories

create table thread_memories (
	memory_id bigserial primary key,
	thread_id bigint not null references threads(thread_id) on delete cascade,
	category text not null,
	content text not null,
	created_at timestamptz not null default NOW(),
	updated_at timestamptz not null default NOW(),
	is_active boolean not null default true,
	metadata jsonb not null default '{}'::jsonb
)

select * from thread_memories


CREATE INDEX idx_messages_thread_created
ON messages (thread_id, created_at DESC)

CREATE INDEX idx_thread_memories_thread_active_created
ON thread_memories (thread_id, is_active, created_at DESC)

CREATE INDEX idx_global_memories_category_created
ON global_memories (category, created_at DESC)
WHERE is_active = TRUE;