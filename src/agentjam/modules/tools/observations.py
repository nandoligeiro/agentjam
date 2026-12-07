"""Bounded, versioned numeric observation envelope."""
from dataclasses import dataclass
import math
import re

@dataclass(frozen=True)
class Measurement:
    name: str
    value: int | float
    unit: str

    def __post_init__(self):
        if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}",self.name):
            raise ValueError("Invalid measurement name")
        if type(self.value) not in (int,float) or not math.isfinite(self.value) or abs(self.value)>1e15:
            raise ValueError("Invalid measurement value")
        if not re.fullmatch(r"[a-zA-Z0-9_%./-]{1,32}",self.unit):
            raise ValueError("Invalid measurement unit")

@dataclass(frozen=True)
class ToolResult:
    status: str
    measurements: tuple[Measurement,...]

    def __post_init__(self):
        if self.status not in ("clear","attention") or not isinstance(self.measurements,tuple):
            raise ValueError("Invalid tool result")
        if not 1<=len(self.measurements)<=32 or any(not isinstance(m,Measurement) for m in self.measurements):
            raise ValueError("Invalid measurements")
        if len({m.name for m in self.measurements})!=len(self.measurements):
            raise ValueError("Duplicate measurement")
