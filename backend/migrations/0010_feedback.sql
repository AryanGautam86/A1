-- Thumbs up or down on A1's answers. The question and answer are kept only when the person
-- ticks "include this question and answer".
CREATE TABLE feedback (
  id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id          uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  message_id       uuid NOT NULL REFERENCES messages ON DELETE CASCADE,
  conversation_id  uuid NOT NULL REFERENCES conversations ON DELETE CASCADE,
  rating           smallint NOT NULL CHECK (rating IN (-1, 1)),
  reason           text CHECK (reason IN ('wrong', 'slow', 'no_action', 'misheard', 'other')),
  comment          text CHECK (length(comment) <= 1000),
  mode             text NOT NULL CHECK (mode IN ('voice', 'normal', 'rag')),
  features         text[] NOT NULL DEFAULT '{}',   -- tools that this answer used
  question         text,                          -- only if shared
  answer           text,                          -- only if shared
  created_at       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (user_id, message_id)
);
CREATE INDEX ON feedback (created_at);
ALTER TABLE feedback ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON feedback FROM PUBLIC, anon, authenticated;
