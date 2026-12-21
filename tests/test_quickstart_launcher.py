"""Exercise the launcher without a daemon or registry."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "deploy/compose/agentjam.sh"
MANIFEST = (
    "AGENTJAM_IMAGE=ghcr.io/nandoligeiro/agentjam@sha256:" + "a" * 64 + "\n"
    "AGENTJAM_WEB_IMAGE=ghcr.io/nandoligeiro/agentjam-web@sha256:" + "b" * 64 + "\n"
)

class QuickstartTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        shutil.copy(SCRIPT, self.path)
        (self.path / "compose.yaml").write_text("services: {}\n")
        (self.path / "images.env").write_text(MANIFEST)
        docker = self.path / "docker"
        docker.write_text("""#!/bin/sh
case "$1" in
  context) printf 'unix:///tmp/test-docker.sock\\n';;
  compose)
    if [ "$2" = version ]; then exit 0; fi
    [ -z "${AGENTJAM_API_TOKEN:-}" ] && [ -z "${AGENTJAM_IMAGE:-}" ] || exit 19
    printf '%s\\n' "$*" >> calls;;
  info) exit "${FAKE_DOCKER_FAIL:-0}";;
  *) exit 19;;
esac
""")
        docker.chmod(0o700)
        self.env = dict(os.environ, PATH=f"{self.path}:{os.environ['PATH']}")
        for key in ("DOCKER_HOST", "DOCKER_CONTEXT"):
            self.env.pop(key, None)

    def run_launcher(self, command="start"):
        return subprocess.run(["sh", str(self.path / "agentjam.sh"), command],
                              cwd="/", env=self.env, text=True, capture_output=True)

    def test_start_is_repeatable_and_token_private(self):
        self.env.update(AGENTJAM_API_TOKEN="ambient", AGENTJAM_IMAGE="ambient")
        first = self.run_launcher()
        self.assertEqual(first.returncode, 0, first.stderr)
        env_file = self.path / ".env"
        initial = env_file.read_text()
        token = initial.split("AGENTJAM_API_TOKEN=")[1].strip()
        self.assertEqual(len(token), 64)
        self.assertNotIn(token, first.stdout + first.stderr)
        self.assertEqual(env_file.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.run_launcher().returncode, 0)
        self.assertEqual(env_file.read_text(), initial)
        self.assertEqual(self.run_launcher("token").stdout.strip(), token)
        self.assertEqual(self.run_launcher("status").returncode, 0)
        self.assertEqual(self.run_launcher("stop").returncode, 0)
        calls = (self.path / "calls").read_text()
        self.assertIn("up -d --wait --wait-timeout 180", calls)
        self.assertIn("stop", calls)
        self.assertNotIn("down", calls)

    def test_doctor_does_not_create_credentials(self):
        self.assertEqual(self.run_launcher("doctor").returncode, 0)
        self.assertFalse((self.path / ".env").exists())

    def test_invalid_manifest_is_rejected(self):
        (self.path / "images.env").write_text(MANIFEST + "EXTRA=bad\n")
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.assertFalse((self.path / ".env").exists())

    def test_changed_digest_does_not_overwrite_existing_env(self):
        self.assertEqual(self.run_launcher().returncode, 0)
        env_file = self.path / ".env"
        initial = env_file.read_text()
        (self.path / "images.env").write_text(MANIFEST.replace("a" * 64, "c" * 64))
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.assertEqual(env_file.read_text(), initial)

    def test_unready_or_remote_docker_does_not_create_credentials(self):
        self.env["FAKE_DOCKER_FAIL"] = "1"
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.env["FAKE_DOCKER_FAIL"] = "0"
        self.env["DOCKER_HOST"] = "tcp://remote:2376"
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.assertFalse((self.path / ".env").exists())

    def test_symlink_env_is_rejected(self):
        other = self.path / "other"
        other.write_text("secret")
        (self.path / ".env").symlink_to(other)
        self.assertNotEqual(self.run_launcher().returncode, 0)
        self.assertEqual(other.read_text(), "secret")

if __name__ == "__main__":
    unittest.main()
