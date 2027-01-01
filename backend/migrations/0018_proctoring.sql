-- Proctoring for events, off unless the organizer turns parts of it on:
-- {"camera": true} a small photo each minute, {"microphone": true} loud-sound flags (no audio is
-- kept), {"screen": true} flags for leaving the page, leaving full screen and pasting.
-- Photos and flags belong to the person's entry, so they go when the event or the person goes.
ALTER TABLE events ADD COLUMN proctoring jsonb NOT NULL DEFAULT '{}';

CREATE TABLE event_flags (
  id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id  uuid NOT NULL,
  user_id   uuid NOT NULL,
  kind      text NOT NULL CHECK (kind IN ('left_page', 'back_on_page', 'left_window', 'left_fullscreen',
                                          'pasted', 'camera_off', 'microphone_off', 'loud')),
  detail    text NOT NULL DEFAULT '' CHECK (length(detail) <= 200),
  at        timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (event_id, user_id) REFERENCES event_entries ON DELETE CASCADE
);
CREATE INDEX ON event_flags (event_id, user_id);

CREATE TABLE event_photos (
  id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_id  uuid NOT NULL,
  user_id   uuid NOT NULL,
  image     bytea NOT NULL CHECK (length(image) <= 60000),  -- a small JPEG
  at        timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (event_id, user_id) REFERENCES event_entries ON DELETE CASCADE
);
CREATE INDEX ON event_photos (event_id, user_id);

ALTER TABLE event_flags ENABLE ROW LEVEL SECURITY;
ALTER TABLE event_photos ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON event_flags, event_photos FROM PUBLIC, anon, authenticated;
