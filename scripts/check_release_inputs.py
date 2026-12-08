"""Fail closed before building a candidate; generated locks must be tracked."""
import os
from pathlib import Path
import re
import subprocess
import tomllib

def check(root,base):
    if not re.fullmatch(r"python:3\.13-slim@sha256:[0-9a-f]{64}",base):
        raise ValueError("Expected approved Python base digest")
    root=Path(root)
    project=tomllib.loads((root/"pyproject.toml").read_text())
    for name,expected in (("requirements-release.in",project["project"]["dependencies"]),
                          ("requirements-build.in",project["build-system"]["requires"])):
        if set((root/name).read_text().splitlines())!=set(expected):
            raise ValueError("Resolver inputs do not match project metadata")
    for name in ("requirements-release.txt","requirements-build.txt","frontend/package-lock.json"):
        subprocess.run(["git","ls-files","--error-unmatch",name],cwd=root,check=True,stdout=subprocess.DEVNULL)
        if not (root/name).is_file() or (root/name).stat().st_size==0:
            raise ValueError("Missing release lock")

if __name__=="__main__":
    check(Path(__file__).resolve().parents[1],os.environ["PYTHON_IMAGE"])
