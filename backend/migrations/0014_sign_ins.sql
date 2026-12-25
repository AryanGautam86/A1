-- Where people come from and which devices they use, for the admin dashboard.
-- Kept coarse on purpose: a country from the browser's time zone, the kind of device, the system
-- and the browser, and the website that sent them. Never an IP address or an exact place.
CREATE TABLE sign_ins (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  kind        text NOT NULL CHECK (kind IN ('signup', 'login')),
  device      text NOT NULL,
  os          text NOT NULL,
  browser     text NOT NULL,
  country     text NOT NULL,
  came_from   text NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ON sign_ins (created_at);
CREATE INDEX ON sign_ins (user_id);
ALTER TABLE sign_ins ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON sign_ins FROM PUBLIC, anon, authenticated;
