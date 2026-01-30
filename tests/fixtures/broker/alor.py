import pytest

from src.brokers.alor.AlorBroker import AlorBroker


@pytest.fixture(scope="session")
async def alor_broker():
    return AlorBroker()