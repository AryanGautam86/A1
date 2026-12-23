-- Counts calls to the AI service, for the daily limits (FRD GR-5).
ALTER TABLE agent_runs ADD COLUMN model_calls int NOT NULL DEFAULT 0;
CREATE INDEX ON agent_runs (started_at);
