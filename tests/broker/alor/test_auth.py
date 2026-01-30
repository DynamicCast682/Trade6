import httpx

from src.configuration import configuration
from src.logger import log

client = httpx.AsyncClient()


async def test_auth():
    data = {
        'token': configuration.broker.alor.refresh_token,
        'allowedPortfolios': ['7502Y65']
    }
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    log.info(data)
    # return
    res = await client.post('https://oauthdev.alor.ru/refresh',
                            json=data,
                            params=data,
                            headers=headers,)
    log.info(res.status_code)
    log.info(res)
    log.info(res.json())

def test_example_auth():
    import http.client
    import json

    conn = http.client.HTTPSConnection("oauthdev.alor.ru")
    payload = json.dumps({
        "token": configuration.broker.alor.refresh_token,
        "allowedPortfolios": [
            "7502Y65"
        ]
    })
    headers = {
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    conn.request("POST", "/refresh", payload, headers)
    res = conn.getresponse()
    data = res.read()
    print(data.decode("utf-8"))