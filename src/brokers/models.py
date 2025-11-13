from pydantic import BaseModel


class AccountId(BaseModel):
    account_id: str

