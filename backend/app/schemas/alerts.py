from pydantic import BaseModel, Field


class AlertBatchUpdate(BaseModel):
    alert_ids: list[int] = Field(min_length=1, max_length=200)
    action: str = Field(pattern="^(acknowledge|resolve)$")
