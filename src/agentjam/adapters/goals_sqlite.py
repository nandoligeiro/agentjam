"""Transactional sequential goal plans; no provider calls inside the store."""
from uuid import uuid4
import math
from agentjam.modules.orchestration.goals import MAX_GOALS

class SQLiteGoalStore:
    def __init__(self,store):
        self.store=store
        with store.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agent_goals(
                    id TEXT PRIMARY KEY,agent_id TEXT NOT NULL REFERENCES agents(id),
                    objective TEXT NOT NULL,success_criteria TEXT NOT NULL,created_at REAL NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('draft','active','review','blocked','stopped','completed'))
                );
                CREATE INDEX IF NOT EXISTS goals_owner ON agent_goals(agent_id,status);
                CREATE TABLE IF NOT EXISTS goal_steps(
                    goal_id TEXT NOT NULL REFERENCES agent_goals(id),position INTEGER NOT NULL,
                    agent_id TEXT NOT NULL REFERENCES agents(id),prompt TEXT NOT NULL,
                    job_id TEXT UNIQUE REFERENCES runtime_jobs(id),
                    PRIMARY KEY(goal_id,position)
                );
            """)

    def create(self,goal):
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM agent_goals WHERE agent_id=?",(goal.agent_id,)).fetchone()[0]>=MAX_GOALS:
                raise ValueError("Goal limit reached")
            db.execute("INSERT INTO agent_goals VALUES(?,?,?,?,?,'draft')",
                       (goal.id,goal.agent_id,goal.objective,goal.success_criteria,goal.created_at))
            db.executemany("INSERT INTO goal_steps(goal_id,position,agent_id,prompt) VALUES(?,?,?,?)",
                           [(goal.id,i,s.agent_id,s.prompt) for i,s in enumerate(goal.steps)])

    def _owned(self,db,agent_id,goal_id):
        row=db.execute("SELECT status FROM agent_goals WHERE id=? AND agent_id=?",(goal_id,agent_id)).fetchone()
        if not row:
            raise LookupError("Goal not found")
        return row[0]

    def _enqueue(self,db,goal_id,now):
        row=db.execute("SELECT position,agent_id,prompt FROM goal_steps WHERE goal_id=? AND job_id IS NULL ORDER BY position LIMIT 1",(goal_id,)).fetchone()
        if not row:
            return False
        position,agent_id,prompt=row
        job_id=str(uuid4())
        db.execute("INSERT INTO runtime_jobs(id,agent_id,prompt,status,due_at) VALUES(?,?,?,'queued',?)",
                   (job_id,agent_id,prompt,now))
        db.execute("UPDATE goal_steps SET job_id=? WHERE goal_id=? AND position=?",(job_id,goal_id,position))
        db.execute("INSERT INTO runtime_job_transitions(job_id,previous_status,status,occurred_at,reason) VALUES(?,NULL,'queued',?,'goal_step_queued')",(job_id,now))
        return True

    def start(self,agent_id,goal_id,now):
        if not math.isfinite(now):
            raise ValueError("Invalid start time")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            status=self._owned(db,agent_id,goal_id)
            if status=="active":
                return {"status":status}
            if status!="draft":
                raise ValueError("Only draft goals may start")
            db.execute("UPDATE agent_goals SET status='active' WHERE id=?",(goal_id,))
            self._enqueue(db,goal_id,now)
            return {"status":"active"}

    def reconcile(self,now):
        if not math.isfinite(now):
            raise ValueError("Invalid reconciliation time")
        changed=0
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            goals=db.execute("""SELECT g.id FROM agent_goals g WHERE g.status='active'
                AND NOT EXISTS (SELECT 1 FROM goal_steps s JOIN runtime_jobs j ON j.id=s.job_id
                    WHERE s.goal_id=g.id AND j.status IN ('queued','running'))
                ORDER BY g.created_at,g.id LIMIT 100""").fetchall()
            for (goal_id,) in goals:
                states=[r[0] for r in db.execute("""SELECT j.status FROM goal_steps s
                    JOIN runtime_jobs j ON j.id=s.job_id WHERE s.goal_id=? ORDER BY s.position""",(goal_id,))]
                if not states or any(s in ("failed","interrupted") for s in states):
                    db.execute("UPDATE agent_goals SET status='blocked' WHERE id=?",(goal_id,))
                    changed+=1
                elif all(s=="succeeded" for s in states):
                    if not self._enqueue(db,goal_id,now):
                        db.execute("UPDATE agent_goals SET status='review' WHERE id=?",(goal_id,))
                    changed+=1
        return changed

    def stop(self,agent_id,goal_id):
        # Stop future orchestration, not an already queued or running job.
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            status=self._owned(db,agent_id,goal_id)
            if status=="stopped":
                return {"status":status}
            if status not in ("draft","active","blocked","review"):
                raise ValueError("Goal already completed")
            db.execute("UPDATE agent_goals SET status='stopped' WHERE id=?",(goal_id,))
            return {"status":"stopped"}

    def complete(self,agent_id,goal_id):
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            status=self._owned(db,agent_id,goal_id)
            if status=="completed":
                return {"status":status}
            if status!="review":
                raise ValueError("Goal requires successful steps and operator review")
            db.execute("UPDATE agent_goals SET status='completed' WHERE id=?",(goal_id,))
            return {"status":"completed"}

    def list(self,agent_id):
        with self.store.connection() as db:
            db.execute("BEGIN")
            goals=[]
            for row in db.execute("SELECT id,agent_id,objective,success_criteria,created_at,status FROM agent_goals WHERE agent_id=? ORDER BY created_at DESC,id",(agent_id,)):
                goal=dict(zip(("id","agent_id","objective","success_criteria","created_at","status"),row))
                goal["steps"]=[dict(zip(("position","agent_id","prompt","job_id","status"),s)) for s in db.execute(
                    """SELECT s.position,s.agent_id,s.prompt,s.job_id,CASE WHEN c.cancelled_before_dispatch=1 AND j.status='interrupted' THEN 'cancelled' ELSE COALESCE(j.status,'pending') END
                    FROM goal_steps s LEFT JOIN runtime_jobs j ON j.id=s.job_id
                    LEFT JOIN runtime_job_cancellations c ON c.job_id=j.id
                    WHERE s.goal_id=? ORDER BY s.position""",(row[0],))]
                goals.append(goal)
            return goals
