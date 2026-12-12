"""Validate candidate base references; shape validation is not approval."""
import re
import sys
from pathlib import Path

EXPECTED = {
    "PYTHON_IMAGE": "python:3.13-slim",
    "NODE_IMAGE": "node:22-alpine",
    "NGINX_IMAGE": "nginxinc/nginx-unprivileged:alpine",
}

def parse_bases(text):
    result = {}
    for line in text.splitlines():
        name, sep, value = line.partition("=")
        if not sep or name not in EXPECTED or name in result:
            raise ValueError("Unexpected or duplicate candidate base")
        if not re.fullmatch(re.escape(EXPECTED[name]) + r"@sha256:[0-9a-f]{64}", value):
            raise ValueError("Candidate base requires a digest")
        result[name] = value
    if result.keys() != EXPECTED.keys():
        raise ValueError("Missing candidate base")
    return result

if __name__ == "__main__":
    parse_bases(Path(sys.argv[1]).read_text())
