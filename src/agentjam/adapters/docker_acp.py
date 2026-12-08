"""Offline ACP fixture runner using a trusted local Docker daemon."""
import asyncio
import re
import json
from pathlib import Path
from uuid import uuid4
from agentjam.adapters.acp import AcpProvider
from agentjam.adapters.process_env import minimal_process_environment
from agentjam.modules.tasks.public import ProviderError

class DockerAcpProvider(AcpProvider):
    def __init__(self, executable: Path, image: str, workspace: Path, timeout: float = 120):
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError("Use an absolute trusted Docker executable")
        if executable.suffix.lower() in (".bat", ".cmd"):
            raise ValueError("Use a native Docker executable")
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise ValueError("Use a trusted local image ID (sha256 digest)")
        super().__init__((str(executable.resolve()),), workspace, timeout)
        self.image = image

    def container_args(self, name: str) -> tuple[str, ...]:
        return (*self.command, "--host", "unix:///var/run/docker.sock", "run",
                "--rm", "--interactive", "--name", name, "--pull=never",
                "--network=none", "--read-only", "--cap-drop=ALL",
                "--security-opt=no-new-privileges", "--user=65534:65534",
                "--memory=256m", "--memory-swap=256m", "--cpus=1",
                "--pids-limit=64", "--ulimit", "nofile=256:256",
                "--ipc=none", "--init", "--log-driver=none",
                "--stop-timeout=2", "--restart=no",
                "--ulimit", "core=0:0", "--ulimit", "fsize=33554432:33554432",
                "--label", "org.agentjam.execution=offline-acp",
                "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777",
                "--tmpfs", "/workspace:rw,noexec,nosuid,nodev,size=32m,mode=1777",
                "--workdir=/workspace", "--env", "HOME=/tmp", self.image)

    async def _verify_image(self):
        # Reject image-declared volumes: Docker would create writable mounts.
        process=await asyncio.create_subprocess_exec(
            *self.command,"--host","unix:///var/run/docker.sock","image","inspect",
            "--format","{{json .Config.Volumes}}",self.image,
            stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,
            env=minimal_process_environment())
        try:
            output,_=await asyncio.wait_for(process.communicate(),5)
            if process.returncode or len(output)>4096 or json.loads(output) not in (None,{}):
                raise ProviderError("Container image verification failed")
        except (ValueError,TimeoutError):
            raise ProviderError("Container image verification failed") from None
        finally:
            if process.returncode is None:
                process.kill()
                await asyncio.wait_for(process.wait(),5)

    async def _execute(self, agent, prompt):
        await self._verify_image()
        name = "agentjam-" + uuid4().hex
        try:
            return await self._turn(agent, prompt, self.container_args(name), "/workspace")
        finally:
            # The daemon owns container lifetime, not the attached CLI process.
            # Cleanup is attempted even if startup or protocol exchange fails.
            try:
                cleanup = await asyncio.create_subprocess_exec(
                    *self.command, "--host", "unix:///var/run/docker.sock",
                    "rm", "--force", name,
                    stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
                    env=minimal_process_environment(),
                )
                try:
                    code = await asyncio.wait_for(cleanup.wait(), 5)
                except TimeoutError:
                    cleanup.kill()
                    await cleanup.wait()
                    raise ProviderError("Container cleanup unconfirmed") from None
                # --rm may have removed the container already. A nonzero exit
                # cannot distinguish absence from daemon failure; verify via list.
                if code:
                    check = await asyncio.create_subprocess_exec(
                        *self.command, "--host", "unix:///var/run/docker.sock",
                        "ps", "-a", "--filter", "name=^/" + name + "$", "--format", "{{.Names}}",
                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                        env=minimal_process_environment(),
                    )
                    try:
                        out, _ = await asyncio.wait_for(check.communicate(), 5)
                    except TimeoutError:
                        check.kill()
                        await check.wait()
                        raise ProviderError("Container cleanup unconfirmed") from None
                    if check.returncode or out.strip():
                        raise ProviderError("Container cleanup unconfirmed")
            except OSError:
                raise ProviderError("Container cleanup unconfirmed") from None
