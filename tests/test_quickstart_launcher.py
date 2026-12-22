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
        for key in ("DOCKER_HOST", "DOCKER_CONTEXT", "COMPOSE_PROJECT_NAME", "COMPOSE_PROFILES"):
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

    def prepare_upgrade(self):
        """Fake distinct projects/volumes and a streamed maintenance snapshot."""
        candidate = self.path / "candidate"
        candidate.mkdir()
        (candidate / "images.env").write_text(MANIFEST.replace("a" * 64, "c" * 64))
        shutil.copy(self.path / "compose.yaml", candidate)
        docker = self.path / "docker"
        docker.write_text("""#!/bin/sh
case "$1" in
    context) echo unix:///tmp/test-docker.sock ;;
    info) exit 0 ;;
    compose)
        shift
        if [ "$1" = version ]; then exit 0; fi
        project=base
        if [ "$1" = -p ]; then project=$2; shift 2; fi
        shift 4
        printf '%s %s\\n' "$project" "$*" >> calls
        case "$*" in
            'ps -aq api') if [ "$project" = base ]; then echo aa; else echo cc; fi ;;
            'ps -aq worker') if [ "$project" = base ]; then echo bb; else echo dd; fi ;;
            pull) exit "${FAIL_PULL:-0}" ;;
            'up -d --wait --wait-timeout 180') if [ "$project" != base ]; then exit "${FAIL_UP:-0}"; fi ;;
        esac ;;
    inspect)
        case "$4" in aa|bb) echo base_data;; cc|dd) echo candidate_data;; *) exit 1;; esac ;;
    ps) if [ "${LIVE_VOLUME:-0}" = 1 ]; then echo running; fi ;;
    run)
        printf 'maintenance %s\\n' "$*" >> calls
        case "$*" in
            *'source=base_data,target=/data'*)
                [ "${FAIL_BACKUP:-0}" = 0 ] || exit 1
                printf 'synthetic verified backup' ;;
            *'source=candidate_data,target=/data'*)
                [ "${FAIL_RESTORE:-0}" = 0 ] || exit 1
                [ "$(cat)" = 'synthetic verified backup' ] || exit 1 ;;
            *) exit 1 ;;
        esac ;;
    *) exit 19 ;;
esac
""")
        docker.chmod(0o700)
        self.assertEqual(self.run_launcher().returncode, 0)
        return candidate

    def upgrade(self, candidate):
        return subprocess.run(["sh", str(self.path / "agentjam.sh"), "upgrade", str(candidate)],
                              cwd="/", env=self.env, text=True, capture_output=True)

    def rollback(self):
        return subprocess.run(["sh", str(self.path / "agentjam.sh"), "rollback", "--accept-previous-state"],
                              cwd="/", env=self.env, text=True, capture_output=True)

    def test_upgrade_copies_to_new_volume_and_rolls_back(self):
        candidate = self.prepare_upgrade()
        original = (self.path / ".env").read_text()
        token = self.run_launcher("token").stdout
        result = self.upgrade(candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        active = (self.path / ".agentjam-active").read_text().strip()
        release = self.path / ".agentjam-releases" / active
        self.assertEqual((release / "backup.db").read_text(), "synthetic verified backup")
        self.assertEqual((release / "backup.db").stat().st_mode & 0o777, 0o600)
        self.assertEqual((self.path / ".env").read_text(), original)
        self.assertEqual(self.run_launcher("token").stdout, token)
        self.assertNotIn(token.strip(), result.stdout + result.stderr)
        self.assertNotEqual(self.run_launcher("rollback").returncode, 0)
        result = self.rollback()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.path / ".agentjam-active").read_text().strip(), "base")
        self.assertTrue(release.exists())
        calls = (self.path / "calls").read_text()
        self.assertLess(calls.index("base stop"), calls.index("maintenance "))
        self.assertNotIn("down", calls)

    def test_failed_preflight_does_not_stop_current_stack(self):
        candidate = self.prepare_upgrade()
        self.env["FAIL_PULL"] = "1"
        self.assertNotEqual(self.upgrade(candidate).returncode, 0)
        self.assertFalse((self.path / ".agentjam-active").exists())
        self.assertNotIn("base stop", (self.path / "calls").read_text())

    def test_backup_or_restore_failure_never_activates_candidate(self):
        candidate = self.prepare_upgrade()
        for key in ("LIVE_VOLUME", "FAIL_BACKUP", "FAIL_RESTORE"):
            with self.subTest(key=key):
                self.env[key] = "1"
                self.assertNotEqual(self.upgrade(candidate).returncode, 0)
                self.assertFalse((self.path / ".agentjam-active").exists())
                self.assertFalse((self.path / ".agentjam-lock").exists())
                del self.env[key]
                self.assertEqual(self.run_launcher().returncode, 0)

    def test_failed_candidate_start_can_roll_back(self):
        candidate = self.prepare_upgrade()
        self.env["FAIL_UP"] = "1"
        self.assertNotEqual(self.upgrade(candidate).returncode, 0)
        self.assertTrue((self.path / ".agentjam-active").exists())
        self.assertEqual(self.rollback().returncode, 0)
        self.assertEqual((self.path / ".agentjam-active").read_text().strip(), "base")

    def test_reject_changed_compose_and_concurrent_operation(self):
        candidate = self.prepare_upgrade()
        (candidate / "compose.yaml").write_text("services: {changed: {}}\n")
        self.assertNotEqual(self.upgrade(candidate).returncode, 0)
        self.assertNotIn("base stop", (self.path / "calls").read_text())
        (self.path / ".agentjam-lock").mkdir()
        self.assertNotEqual(self.run_launcher().returncode, 0)

if __name__ == "__main__":
    unittest.main()
