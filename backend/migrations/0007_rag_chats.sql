-- Agentic RAG chats are kept apart from normal chats. NULL: a normal chat.
-- Otherwise where the agent searches: 'files' (all uploaded files), 'web', or 'file:<name>'.
ALTER TABLE conversations ADD COLUMN rag_scope text;
