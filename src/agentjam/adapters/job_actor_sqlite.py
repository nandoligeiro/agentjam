"""Durable attribution for manual job admission, not execution authorization."""
class SQLiteJobActors:
    def __init__(self,store):
        self.store=store
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS runtime_job_actors(
                job_id TEXT PRIMARY KEY REFERENCES runtime_jobs(id),
                actor_id TEXT NOT NULL)""")
