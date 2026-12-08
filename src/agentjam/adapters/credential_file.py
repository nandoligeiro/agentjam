"""POSIX mounted-secret resolver. No environment value or path from agent input."""
import os
import stat
from pathlib import Path
from dataclasses import dataclass
from agentjam.modules.credentials.public import CredentialValue,CredentialUnavailable,EnvironmentReference

@dataclass(frozen=True)
class FileReference:
    name: str

    def __post_init__(self):
        EnvironmentReference(self.name)

class FileCredentialResolver:
    def __init__(self,root: Path):
        if os.name!="posix" or not hasattr(os,"O_NOFOLLOW"):
            raise ValueError("File credential resolver requires POSIX no-follow support")
        if not root.is_absolute() or root.is_symlink() or not root.is_dir():
            raise ValueError("Use a trusted absolute secret directory")
        self.root=root.resolve(strict=True)

    def resolve(self,reference: FileReference):
        try:
            EnvironmentReference(reference.name)
            directory=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
            try:
                fd=os.open(reference.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=directory)
                with os.fdopen(fd,"rb") as stream:
                    info=os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o077:
                        raise ValueError()
                    data=stream.read(16385)
                    if not data or len(data)>16384:
                        raise ValueError()
                value=data.decode("utf-8").rstrip("\r\n")
                if not value.strip() or "\0" in value:
                    raise ValueError()
                return CredentialValue(value)
            finally:
                os.close(directory)
        except (OSError,ValueError):
            raise CredentialUnavailable("Credential unavailable") from None
