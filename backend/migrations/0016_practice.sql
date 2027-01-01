-- Practice in Platform mode: each person's best try at each practice problem.
-- The problems themselves are files in the code (app/platform/practice/practice.json).
CREATE TABLE practice_tries (
  user_id     uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  slug        text NOT NULL CHECK (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' AND length(slug) <= 80),
  language    text NOT NULL CHECK (language IN ('python', 'javascript')),
  code        text NOT NULL CHECK (length(code) <= 50000),  -- of the best try
  passed      smallint NOT NULL,
  total       smallint NOT NULL,
  tries       integer NOT NULL DEFAULT 1,
  solved_at   timestamptz,         -- the first time every test passed
  updated_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, slug)
);
ALTER TABLE practice_tries ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON practice_tries FROM PUBLIC, anon, authenticated;
