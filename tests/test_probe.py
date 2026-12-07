from unittest.mock import patch,MagicMock
from agentjam import probe

def test_probe_no_token(monkeypatch):
    monkeypatch.delenv("AGENTJAM_API_TOKEN",raising=False)
    monkeypatch.setattr("sys.argv",["probe","health"])
    assert probe.main()==1

def test_probe_rejects_arbitrary_endpoint(monkeypatch):
    monkeypatch.setattr("sys.argv",["probe","https://example.invalid"])
    assert probe.main()==2

def test_probe_authenticated_loopback(monkeypatch):
    monkeypatch.setenv("AGENTJAM_API_TOKEN","synthetic-token")
    monkeypatch.setattr("sys.argv",["probe","ready"])
    with patch("urllib.request.build_opener") as build:
        opener=build.return_value
        response=opener.open.return_value.__enter__.return_value
        response.status=200
        response.read.return_value=b'{"status":"ready"}'
        assert probe.main()==0
        request=opener.open.call_args.args[0]
        assert request.full_url=="http://127.0.0.1:8000/ready"
        assert request.get_header("Authorization")=="Bearer synthetic-token"
        response.read.return_value=b'{"status":"not_ready"}'
        assert probe.main()==1
        opener.open.side_effect=OSError()
        assert probe.main()==1
