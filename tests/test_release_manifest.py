import importlib.util
from pathlib import Path
import hashlib
import pytest

def load(name):
    path=Path(__file__).resolve().parents[1]/"scripts"/(name+".py")
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

manifest=load("release_manifest").manifest
check=load("check_release_inputs").check

def test_manifest_content_and_revision(tmp_path):
    (tmp_path/"artifact.tar").write_bytes(b"synthetic")
    result=manifest(tmp_path,"a"*40)
    assert result=={"schema_version":1,"revision":"a"*40,"files":[
        {"name":"artifact.tar","sha256":hashlib.sha256(b"synthetic").hexdigest(),"size":9}]}
    with pytest.raises(ValueError):
        manifest(tmp_path,"main")

def test_manifest_rejects_symlink(tmp_path):
    (tmp_path/"target").write_text("synthetic")
    (tmp_path/"link").symlink_to(tmp_path/"target")
    with pytest.raises(ValueError):
        manifest(tmp_path,"a"*40)

def test_release_requires_digest(tmp_path):
    with pytest.raises(ValueError,match="digest"):
        check(tmp_path,"python:3.13-slim")
