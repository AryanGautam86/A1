-- Platform mode: coding contests, online assessments, quizzes, quant tests and hackathons that
-- anyone logged in can organize, and anyone logged in can take.
-- Each question is one JSON "spec" with its answer and hidden tests. The server never sends
-- those to the people taking it: the page gets a copy without them (app/platform/marking.py).
CREATE TABLE events (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_id    uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  kind        text NOT NULL CHECK (kind IN ('coding', 'assessment', 'quiz', 'quant', 'hackathon')),
  title       text NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
  about       text NOT NULL DEFAULT '' CHECK (length(about) <= 5000),
  starts_at   timestamptz NOT NULL,
  ends_at     timestamptz NOT NULL,
  minutes     integer CHECK (minutes BETWEEN 1 AND 1440),  -- each person's own time; none: until the end
  listed      boolean NOT NULL DEFAULT true,               -- false: only people with the link find it
  results     text NOT NULL DEFAULT 'now' CHECK (results IN ('now', 'end')),  -- when marks are shown
  created_at  timestamptz NOT NULL DEFAULT now(),
  CHECK (ends_at > starts_at)
);
CREATE INDEX ON events (owner_id);
CREATE INDEX ON events (ends_at) WHERE listed;

CREATE TABLE event_questions (
  id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  event_id    uuid NOT NULL REFERENCES events ON DELETE CASCADE,
  position    smallint NOT NULL,
  spec        jsonb NOT NULL,
  UNIQUE (event_id, position)
);

-- One row for each person who started an event.
CREATE TABLE event_entries (
  event_id     uuid NOT NULL REFERENCES events ON DELETE CASCADE,
  user_id      uuid NOT NULL REFERENCES users ON DELETE CASCADE,
  started_at   timestamptz NOT NULL DEFAULT now(),
  finished_at  timestamptz,
  PRIMARY KEY (event_id, user_id)
);
CREATE INDEX ON event_entries (user_id);

-- The latest answer to each question (for code: the best one), marked by the server.
CREATE TABLE event_answers (
  event_id     uuid NOT NULL,
  question_id  uuid NOT NULL REFERENCES event_questions ON DELETE CASCADE,
  user_id      uuid NOT NULL,
  answer       jsonb NOT NULL,
  score        numeric,          -- none until the organizer marks it (hackathon work)
  verdict      text NOT NULL DEFAULT '',
  tries        integer NOT NULL DEFAULT 1,
  answered_at  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (question_id, user_id),
  FOREIGN KEY (event_id, user_id) REFERENCES event_entries ON DELETE CASCADE
);
CREATE INDEX ON event_answers (event_id);

ALTER TABLE events ENABLE ROW LEVEL SECURITY;
ALTER TABLE event_questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE event_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE event_answers ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON events, event_questions, event_entries, event_answers FROM PUBLIC, anon, authenticated;
