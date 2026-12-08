"""Local offline maintenance. Never prints database content."""
import argparse
import json
from agentjam.adapters.runtime_maintenance import inspect_recovery,retention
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
    inspect=sub.add_parser("inspect-recovery")
    inspect.add_argument("source",type=Path)
    prune=sub.add_parser("retention")
    prune.add_argument("source",type=Path)
    prune.add_argument("--days",type=int,required=True)
    prune.add_argument("--apply",action="store_true",help="Delete eligible metadata; stop all writers and back up first")
    args=parser.parse_args()
    try:
        if args.command=="verify":
            verify_database(args.source)
        elif args.command=="backup":
            backup_database(args.source,args.destination)
        elif args.command=="restore":
            restore_database(args.source,args.destination)
        elif args.command=="inspect-recovery":
            print(json.dumps(inspect_recovery(args.source),sort_keys=True))
            return 0
        else:
            print(json.dumps({"applied":args.apply,"counts":retention(args.source,args.days,args.apply)},sort_keys=True))
            return 0
    except Exception:
        parser.exit(1,"Maintenance failed; review local paths, permissions and database integrity.\n")
    print("Maintenance operation completed.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
