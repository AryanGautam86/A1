-- The local embedding model gives 384 numbers instead of 1024. Both tables are empty.
DROP INDEX IF EXISTS memories_embedding_idx;
DROP INDEX IF EXISTS document_chunks_embedding_idx;
ALTER TABLE memories ALTER COLUMN embedding TYPE vector(384) USING NULL;
ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector(384) USING NULL;
CREATE INDEX document_chunks_embedding_idx ON document_chunks
  USING hnsw (embedding vector_cosine_ops);
-- No such index on memories: one person has few, so an exact search is fast.

-- The same fact is stored once.
CREATE UNIQUE INDEX one_active_memory ON memories (user_id, lower(content)) WHERE is_active;

-- Messages up to here were already checked for things to remember.
ALTER TABLE conversations ADD COLUMN remembered_seq bigint NOT NULL DEFAULT 0;

-- At most one waiting clean-up job for each conversation.
CREATE UNIQUE INDEX one_queued_job ON jobs (kind, (payload->>'conversation_id'))
  WHERE status = 'queued';
