-- Clicks and page views for the admin dashboard. Only the name of the button or page,
-- such as 'choose:voice' or 'page:files', never what anyone typed.
CREATE TABLE ui_events (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  name        text NOT NULL CHECK (name ~ '^[a-z0-9_.:-]{1,60}$'),
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON ui_events (created_at);
ALTER TABLE ui_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ui_events FROM PUBLIC, anon, authenticated;
