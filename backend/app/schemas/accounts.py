from pydantic import BaseModel, ConfigDict


class AccountOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: str
    account_name: str
    platform: str
    status: str
    is_mock: bool
