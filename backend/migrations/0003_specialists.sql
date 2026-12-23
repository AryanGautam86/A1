-- Which request started a specialist's run, so the answer can be handed back.
ALTER TABLE agent_runs ADD COLUMN parent_call_id uuid REFERENCES tool_calls ON DELETE CASCADE;
CREATE INDEX ON agent_runs (parent_call_id);

-- OpenStreetMap data may be stored, so saved places keep their position.
-- place_id looks like "osm:node/123". A Google place would be "google:...".
ALTER TABLE saved_places
  ADD COLUMN name text NOT NULL DEFAULT '',
  ADD COLUMN latitude double precision,
  ADD COLUMN longitude double precision;
