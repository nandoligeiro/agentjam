"""Read-only worker progress probe; does not query or mutate shared SQLite."""
from agentjam.adapters.worker_progress import marker_path,healthy

def main():
    try:
        return 0 if healthy(marker_path(),45) else 1
    except Exception:
        return 1

if __name__=="__main__":
    raise SystemExit(main())
