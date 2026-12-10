-- Explicit SQLite rollback for Schema v7 -> v6
DROP TABLE IF EXISTS institutional_policy_versions;
DROP INDEX IF EXISTS idx_agent_traces_task_seq;
DROP TABLE IF EXISTS agent_task_traces;
DROP INDEX IF EXISTS idx_agent_checkpoints_task_seq;
DROP TABLE IF EXISTS agent_task_checkpoints;
DROP INDEX IF EXISTS idx_agent_tasks_state_expires;
DROP INDEX IF EXISTS idx_agent_tasks_actor_created;
DROP TABLE IF EXISTS agent_tasks;
PRAGMA user_version = 6;
