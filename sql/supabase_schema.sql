-- ReviewLens Optional Supabase Schema
-- Run this SQL once in your Supabase project's SQL Editor.
-- Access is restricted exclusively to the server-side service role key (no public anon/authenticated policies).

CREATE TABLE IF NOT EXISTS public.users (
    email TEXT PRIMARY KEY,
    name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL DEFAULT '',
    salt TEXT NOT NULL DEFAULT '',
    iterations INTEGER NOT NULL DEFAULT 600000,
    tier TEXT NOT NULL DEFAULT 'Member (unverified)',
    auth_method TEXT NOT NULL DEFAULT 'password',
    member_since TEXT NOT NULL DEFAULT '2026',
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    email_verified_at TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    lockout_fails INTEGER NOT NULL DEFAULT 0,
    locked_until DOUBLE PRECISION NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_users_email ON public.users (email);
CREATE INDEX IF NOT EXISTS idx_users_created_at ON public.users (created_at);

CREATE TABLE IF NOT EXISTS public.saved_analyses (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL,
    title TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'analysis',
    source TEXT NOT NULL DEFAULT 'ReviewLens',
    created_at TEXT NOT NULL,
    counts JSONB NOT NULL DEFAULT '{}'::jsonb,
    nss DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    aspects JSONB NOT NULL DEFAULT '[]'::jsonb,
    quotes JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_saved_analyses_email ON public.saved_analyses (email);
CREATE INDEX IF NOT EXISTS idx_saved_analyses_created_at ON public.saved_analyses (created_at DESC);

-- Enable Row Level Security with NO public policies (service_role bypasses RLS server-side)
ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.saved_analyses ENABLE ROW LEVEL SECURITY;

REVOKE ALL ON TABLE public.users FROM anon, authenticated;
REVOKE ALL ON TABLE public.saved_analyses FROM anon, authenticated;
