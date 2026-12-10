import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location("benchmark_standalone",Path(__file__).resolve().parents[1]/"scripts"/"benchmark_standalone.py")
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def test_synthetic_baseline():
    result=module.benchmark(3)
    assert result["jobs"]==3
    assert result["jobs_per_second"]>0
    for stage in ("enqueue","tick"):
        assert result[stage]["p95_ms"]>=result[stage]["median_ms"]>=0

@pytest.mark.parametrize("count",[0,1001,True])
def test_benchmark_bounds(count):
    with pytest.raises(ValueError):
        module.benchmark(count)
