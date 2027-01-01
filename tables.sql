-- Run this once in Supabase: open SQL Editor, paste all of it, press Run.

-- One row for each conversation.
create table chats (
  id bigint generated always as identity primary key,
  title text not null,
  created_at timestamptz not null default now()
);

-- One row for each message. chat_id says which conversation it belongs to.
-- Deleting a chat deletes its messages too.
create table messages (
  id bigint generated always as identity primary key,
  chat_id bigint not null references chats (id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  created_at timestamptz not null default now()
);

-- Makes finding all the messages of one chat quick.
create index messages_chat_id on messages (chat_id);

-- Lock both tables, so the publishable key can't read or change anything.
alter table chats enable row level security;
alter table messages enable row level security;

-- Let the backend, which has the secret key, use them.
grant select, insert, update, delete on chats, messages to service_role;
