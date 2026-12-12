import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("candidate_bases", Path(__file__).resolve().parents[1] / "scripts/check_candidate_bases.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def fixture():
    return "\n".join(f"{key}={value}@sha256:" + "a"*64 for key,value in module.EXPECTED.items())

def test_complete_candidate_base_proposal():
    assert set(module.parse_bases(fixture())) == set(module.EXPECTED)

@pytest.mark.parametrize("mutate", [
    lambda s: s.replace("@sha256:" + "a"*64, ""),
    lambda s: s + "\n" + s.splitlines()[0],
    lambda s: s + "\nPATH=/tmp",
    lambda s: "\n".join(s.splitlines()[:-1]),
    lambda s: s.replace("python:3.13-slim", "other:latest"),
    lambda s: s.replace("a"*64, "g"*64),
])
def test_invalid_base_proposal(mutate):
    with pytest.raises(ValueError):
        module.parse_bases(mutate(fixture()))
