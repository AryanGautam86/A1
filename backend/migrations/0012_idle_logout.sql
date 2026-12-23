-- A login ends after 30 minutes without use. The page tells the server when the person is active.
ALTER TABLE sessions ADD COLUMN last_active timestamptz NOT NULL DEFAULT now();
