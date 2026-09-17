from typing import Literal

from pydantic import BaseModel

CheckStatus = Literal["ok", "down"]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    db: CheckStatus
    redis: CheckStatus
