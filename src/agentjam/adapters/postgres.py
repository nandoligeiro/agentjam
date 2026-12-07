"""Standalone PostgreSQL agent/task repository pilot.

Not a replacement for the complete SQLite runtime store.
"""
from contextlib import contextmanager
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import Task
from agentjam.adapters.postgres_migrations import migrate

class PostgresAgentTaskStore:
    def __init__(self,dsn: str):
        if not dsn:
            raise ValueError("PostgreSQL connection configuration required")
        self._dsn=dsn

    @contextmanager
    def _connection(self):
        import psycopg
        with psycopg.connect(self._dsn,connect_timeout=5) as connection:
            connection.execute("SET LOCAL statement_timeout = '15s'")
            connection.execute("SET LOCAL lock_timeout = '5s'")
            connection.execute("SET LOCAL search_path TO agentjam_pilot, pg_catalog")
            yield connection

    def initialize(self):
        import psycopg
        with psycopg.connect(self._dsn,connect_timeout=5) as connection:
            migrate(connection)

    def save_agent(self,agent: Agent):
        with self._connection() as db:
            db.execute("INSERT INTO agents(id,name,instructions) VALUES(%s,%s,%s)",
                       (agent.id,agent.name,agent.instructions))

    def get_agent(self,agent_id: str):
        with self._connection() as db:
            row=db.execute("SELECT id,name,instructions FROM agents WHERE id=%s",(agent_id,)).fetchone()
            return Agent(*row) if row else None

    def list_agents(self):
        with self._connection() as db:
            return [Agent(*row) for row in db.execute("SELECT id,name,instructions FROM agents ORDER BY ordinal")]

    def save_task(self,task: Task):
        with self._connection() as db:
            db.execute("INSERT INTO tasks(id,agent_id,prompt,result) VALUES(%s,%s,%s,%s)",
                       (task.id,task.agent_id,task.prompt,task.result))

    def list_tasks(self,agent_id: str):
        with self._connection() as db:
            return [Task(*row) for row in db.execute(
                "SELECT id,agent_id,prompt,result FROM tasks WHERE agent_id=%s ORDER BY ordinal",(agent_id,))]
