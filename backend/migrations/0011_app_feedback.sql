-- "Send feedback" from the account menu: bugs, ideas and a rating of A1 as a whole.
CREATE TABLE app_feedback (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  kind        text NOT NULL CHECK (kind IN ('bug', 'idea', 'other')),
  stars       smallint CHECK (stars BETWEEN 1 AND 5),
  message     text NOT NULL CHECK (length(message) BETWEEN 1 AND 2000),
  page        text CHECK (page ~ '^[a-z0-9_-]{1,30}$'),   -- where they were, such as 'chat'
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON app_feedback (created_at);
ALTER TABLE app_feedback ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON app_feedback FROM PUBLIC, anon, authenticated;
