import os
from agentjam.modules.governance.budget import BudgetLimits
from agentjam.adapters.budget_sqlite import SQLiteExecutionBudget

def configured_budget(store):
    return SQLiteExecutionBudget(store,BudgetLimits(
        int(os.getenv("AGENTJAM_BUDGET_PER_HOUR","60")),
        int(os.getenv("AGENTJAM_BUDGET_CONCURRENT","1"))))
