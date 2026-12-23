-- Accounts: everyone signs up with an email address and a password.
ALTER TABLE users ADD COLUMN password text;           -- scrypt: salt$hash; empty for the old local user
CREATE TABLE sessions (
  token_hash  text PRIMARY KEY,                       -- the browser has the token, we keep only its hash
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  expires_at  timestamptz NOT NULL
);
CREATE INDEX ON sessions (user_id);
ALTER TABLE sessions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON sessions FROM PUBLIC, anon, authenticated;
