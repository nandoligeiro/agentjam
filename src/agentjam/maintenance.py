"""Local offline maintenance. Never prints database content."""
import argparse
from pathlib import Path
from agentjam.adapters.backup import backup_database,restore_database,verify_database

def main():
    parser=argparse.ArgumentParser(description="AgentJam offline database maintenance")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("backup","restore","verify"):
        command=sub.add_parser(name)
        command.add_argument("source",type=Path)
        if name!="verify":
            command.add_argument("destination",type=Path)
    args=parser.parse_args()
    try:
        if args.command=="verify":
            verify_database(args.source)
        elif args.command=="backup":
            backup_database(args.source,args.destination)
        else:
            restore_database(args.source,args.destination)
    except Exception:
        parser.exit(1,"Maintenance failed; review local paths, permissions and database integrity.\n")
    print("Maintenance operation completed.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
