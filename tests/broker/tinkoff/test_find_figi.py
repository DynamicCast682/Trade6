from src.logger import log


async def test_find_crz(sandbox_broker):
    # CNY-12.25, CRZ5
    futures = await sandbox_broker.get_futures()
    # log.info(futures['name'])
    string = 'gdh'
    crz_find = futures[futures['name'].str.lower().str.contains(string) | futures['ticker'].str.lower().str.contains(string)]
    log.info(crz_find)