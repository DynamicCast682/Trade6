import asyncio

from brokers.tinkoff.TinkoffBroker import TinkoffBroker

broker = TinkoffBroker()


async def main():
    ...
    # await broker.run()


if __name__ == '__main__':
    asyncio.run(main())
