from dataclasses import dataclass
from typing import Literal

Target = Literal["analytics", "intelligent"]


@dataclass(frozen=True)
class GatewayResponse:
    status_code: int
    content: bytes
    headers: dict[str, str]
