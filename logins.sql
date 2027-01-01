-- Run this once in Supabase, after tables.sql.

-- Every chat gets an owner. auth.users is Supabase's own list of accounts.
-- Deleting an account deletes its chats too.
alter table chats add column user_id uuid references auth.users (id) on delete cascade;

-- Makes finding all the chats of one person quick.
create index chats_user_id on chats (user_id);
