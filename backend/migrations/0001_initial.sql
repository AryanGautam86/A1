-- Initial schema. Explained in docs/FRD.md, section 11.

CREATE EXTENSION IF NOT EXISTS vector;

-- ---------- User and apps ----------
CREATE TABLE users (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  email        text UNIQUE NOT NULL,
  display_name text,
  timezone     text NOT NULL DEFAULT 'Asia/Kolkata',
  settings     jsonb NOT NULL DEFAULT '{}',   -- voice, language, daily limit
  created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE connections (
  id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id           uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  provider          text NOT NULL,             -- google, figma, mcp:<name>
  account_label     text NOT NULL,
  scopes            text[] NOT NULL DEFAULT '{}',
  token_encrypted   bytea,                     -- encrypted in the app; key kept elsewhere
  token_expires_at  timestamptz,
  status            text NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active','expired','revoked','error')),
  created_at        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, provider, account_label)
);

CREATE TABLE agent_settings (
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  agent_name  text NOT NULL,
  enabled     boolean NOT NULL DEFAULT true,
  overrides   jsonb NOT NULL DEFAULT '{}',
  PRIMARY KEY (user_id, agent_name)
);

CREATE TABLE saved_places (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  label       text NOT NULL,                   -- home, office
  place_id    text NOT NULL,                   -- Google place ID only
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, label)
);

-- ---------- Conversation ----------
CREATE TABLE conversations (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  title       text,
  is_private  boolean NOT NULL DEFAULT false,  -- true = save no memories
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON conversations (user_id, updated_at DESC);

CREATE TABLE agent_runs (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  parent_run_id    uuid REFERENCES agent_runs ON DELETE CASCADE,  -- set for specialists
  agent_name       text NOT NULL,
  agent_version    int  NOT NULL,
  model            text NOT NULL,
  task             text,
  status           text NOT NULL DEFAULT 'running'
                   CHECK (status IN ('running','waiting_approval','completed',
                                     'failed','cancelled')),
  saw_untrusted    boolean NOT NULL DEFAULT false,  -- GR-3
  input_tokens     bigint NOT NULL DEFAULT 0,
  cached_tokens    bigint NOT NULL DEFAULT 0,
  output_tokens    bigint NOT NULL DEFAULT 0,
  cost_usd         numeric(12,6) NOT NULL DEFAULT 0,
  error            text,
  started_at       timestamptz NOT NULL DEFAULT now(),
  finished_at      timestamptz
);
CREATE INDEX ON agent_runs (conversation_id, started_at);
CREATE INDEX ON agent_runs (parent_run_id);

CREATE TABLE messages (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  run_id           uuid REFERENCES agent_runs ON DELETE CASCADE,
  seq              bigint GENERATED ALWAYS AS IDENTITY,   -- exact order
  role             text NOT NULL CHECK (role IN ('user','assistant','system')),
  channel          text NOT NULL DEFAULT 'text'
                   CHECK (channel IN ('text','voice','internal')),
  content          jsonb NOT NULL,             -- full model blocks, stored unchanged
  plain_text       text,                       -- for display and search
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON messages (conversation_id, seq);
CREATE INDEX ON messages (run_id, seq);

CREATE TABLE conversation_summaries (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  up_to_seq        bigint NOT NULL,            -- covers messages up to here
  summary          text NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (conversation_id, up_to_seq)
);

CREATE TABLE artifacts (                       -- screen cards and large results
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  run_id           uuid REFERENCES agent_runs ON DELETE SET NULL,
  kind             text NOT NULL,              -- map, chart, table, email_draft ...
  title            text,
  data             jsonb NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON artifacts (conversation_id, created_at);

-- ---------- Tools and approval ----------
CREATE TABLE devices (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id          uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  name             text NOT NULL,              -- "My laptop"
  platform         text NOT NULL CHECK (platform IN ('windows','android')),
  credential_hash  text NOT NULL,              -- the key itself stays on the device
  capabilities     text[] NOT NULL DEFAULT '{}',
  status           text NOT NULL DEFAULT 'active' CHECK (status IN ('active','unlinked')),
  last_seen_at     timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, name)
);

CREATE TABLE device_apps (                     -- apps the user allows
  device_id        uuid NOT NULL REFERENCES devices ON DELETE CASCADE,
  app_id           text NOT NULL,              -- program path or Android package
  display_name     text NOT NULL,
  access           text NOT NULL DEFAULT 'open_only'
                   CHECK (access IN ('open_only','control')),
  PRIMARY KEY (device_id, app_id)
);

CREATE TABLE device_sessions (                 -- one approved period of control
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  device_id        uuid NOT NULL REFERENCES devices ON DELETE CASCADE,
  run_id           uuid NOT NULL REFERENCES agent_runs ON DELETE CASCADE,
  task             text NOT NULL,
  allowed_apps     text[] NOT NULL,            -- fixed when approved
  status           text NOT NULL DEFAULT 'pending'
                   CHECK (status IN ('pending','active','paused','completed',
                                     'stopped','expired','rejected','failed')),
  action_count     int NOT NULL DEFAULT 0,
  max_actions      int NOT NULL DEFAULT 60,
  expires_at       timestamptz NOT NULL DEFAULT now() + interval '15 minutes',
  end_reason       text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  ended_at         timestamptz,
  CHECK (action_count <= max_actions)
);
CREATE UNIQUE INDEX one_open_session ON device_sessions (device_id)
  WHERE status IN ('pending','active','paused');

CREATE TABLE tool_calls (
  id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  run_id           uuid NOT NULL REFERENCES agent_runs ON DELETE CASCADE,
  device_session_id uuid REFERENCES device_sessions ON DELETE SET NULL,
  model_call_id    text NOT NULL,              -- ID given by the model
  tool_name        text NOT NULL,
  input            jsonb NOT NULL,
  risk_level       smallint NOT NULL CHECK (risk_level BETWEEN 0 AND 4),
  status           text NOT NULL DEFAULT 'proposed'
                   CHECK (status IN ('proposed','pending','approved','executing',
                                     'executed','failed','unknown',
                                     'rejected','expired','blocked')),
  result           jsonb,
  error            text,
  started_at       timestamptz,
  finished_at      timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (run_id, model_call_id)               -- stops double execution
);

CREATE TABLE approvals (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  tool_call_id  uuid NOT NULL REFERENCES tool_calls ON DELETE CASCADE,
  user_id       uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  preview       jsonb NOT NULL,                -- exactly what the user sees
  input_hash    text NOT NULL,                 -- approval is valid for this input only
  status        text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending','approved','rejected','expired','replaced')),
  decided_via   text CHECK (decided_via IN ('screen','voice')),
  decided_at    timestamptz,
  used_at       timestamptz,                   -- works once
  expires_at    timestamptz NOT NULL DEFAULT now() + interval '10 minutes',
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX one_pending_approval ON approvals (tool_call_id)
  WHERE status = 'pending';
CREATE INDEX ON approvals (user_id, status, expires_at);

-- ---------- Memory and files ----------
CREATE TABLE memories (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id            uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  kind               text NOT NULL
                     CHECK (kind IN ('fact','preference','person','place','event')),
  content            text NOT NULL,
  embedding          vector(1024),
  search_text        tsvector GENERATED ALWAYS AS
                     (to_tsvector('simple', content)) STORED,
  importance         smallint NOT NULL DEFAULT 3 CHECK (importance BETWEEN 1 AND 5),
  source_message_id  uuid REFERENCES messages ON DELETE SET NULL,
  replaced_by        uuid REFERENCES memories ON DELETE SET NULL,
  is_active          boolean NOT NULL DEFAULT true,
  last_used_at       timestamptz,
  expires_at         timestamptz,
  created_at         timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON memories (user_id) WHERE is_active;
CREATE INDEX ON memories USING hnsw (embedding vector_cosine_ops) WHERE is_active;
CREATE INDEX ON memories USING gin (search_text);

CREATE TABLE documents (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  filename    text NOT NULL,
  mime_type   text NOT NULL,
  size_bytes  bigint NOT NULL,
  sha256      text NOT NULL,
  path        text NOT NULL,                   -- file is on disk, not in the database
  profile     jsonb,                           -- columns, types, row count
  status      text NOT NULL DEFAULT 'processing'
              CHECK (status IN ('processing','ready','failed')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, sha256)
);

CREATE TABLE document_chunks (
  id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  document_id  uuid NOT NULL REFERENCES documents ON DELETE CASCADE,
  chunk_no     int NOT NULL,
  page_no      int,
  content      text NOT NULL,
  embedding    vector(1024),
  UNIQUE (document_id, chunk_no)
);
CREATE INDEX ON document_chunks USING hnsw (embedding vector_cosine_ops);

-- ---------- Safety and background jobs ----------
CREATE TABLE guardrail_events (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id      uuid REFERENCES agent_runs ON DELETE CASCADE,
  checkpoint  text NOT NULL CHECK (checkpoint IN ('input','tool','output')),
  rule        text NOT NULL,
  action      text NOT NULL CHECK (action IN ('allowed','redacted','blocked','escalated')),
  details     jsonb NOT NULL DEFAULT '{}',
  created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE audit_log (                       -- add only; no foreign keys on purpose
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL,
  actor       text NOT NULL,                   -- user, system, agent:<name>
  action      text NOT NULL,
  target      text,
  details     jsonb NOT NULL DEFAULT '{}',     -- no secrets or full email text
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON audit_log (user_id, created_at DESC);

CREATE FUNCTION block_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'audit_log is append-only';
END $$;
CREATE TRIGGER audit_log_append_only BEFORE UPDATE OR DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION block_audit_change();

CREATE TABLE jobs (                            -- simple queue, no Redis needed
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind        text NOT NULL,                   -- extract_memory, embed_document ...
  payload     jsonb NOT NULL,
  status      text NOT NULL DEFAULT 'queued'
              CHECK (status IN ('queued','running','done','failed')),
  attempts    int NOT NULL DEFAULT 0,
  run_after   timestamptz NOT NULL DEFAULT now(),
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON jobs (run_after) WHERE status = 'queued';

-- ---------- Supabase: lock every table ----------
-- No policies are added, so only the backend (the table owner) can read data.
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'public' LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t.tablename);
  END LOOP;
END $$;
