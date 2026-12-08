"""Create a bounded SHA-256 manifest of an explicit release evidence directory."""
import argparse
import hashlib
import json
from pathlib import Path
import re

def manifest(root,revision):
    if not re.fullmatch(r"[0-9a-f]{40}",revision):
        raise ValueError("Expected full Git commit SHA")
    root=Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Expected release directory")
    files=[]
    for entry in sorted(root.iterdir()):
        if entry.name=="manifest.json":
            continue
        if entry.is_symlink() or not entry.is_file() or not re.fullmatch(r"[A-Za-z0-9._-]{1,120}",entry.name):
            raise ValueError("Unexpected release entry")
        digest=hashlib.sha256()
        with entry.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""):
                digest.update(block)
        files.append({"name":entry.name,"sha256":digest.hexdigest(),"size":entry.stat().st_size})
    if not files:
        raise ValueError("Empty release evidence")
    return {"schema_version":1,"revision":revision,"files":files}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    parser.add_argument("revision")
    args=parser.parse_args()
    result=manifest(args.directory,args.revision)
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
