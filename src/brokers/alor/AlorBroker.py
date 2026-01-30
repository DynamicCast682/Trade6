import httpx

from src.configuration import configuration


class AlorBroker:
    client = httpx.AsyncClient()
    def __init__(self):
        ...

    async def get_access_token(self):
        ...