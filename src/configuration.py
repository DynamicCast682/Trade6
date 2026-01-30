import os.path
from os.path import abspath, dirname

from dotenv import load_dotenv
from tinkoff.invest import AsyncClient
from tinkoff.invest.constants import INVEST_GRPC_API_SANDBOX, INVEST_GRPC_API

src_path = dirname(__file__)

dotenv_path = abspath(os.path.join(src_path, '..', '.env'))

load_dotenv(dotenv_path)




class TinkoffConf:
    token = os.environ["TINKOFF_TOKEN"]
    is_sandbox = True
    target = INVEST_GRPC_API_SANDBOX if is_sandbox else INVEST_GRPC_API

    def get_tinkoff_client(self):
        if self.is_sandbox:
            return AsyncClient(token=self.token,
                               sandbox_token=self.token,
                               target=self.target)
        return AsyncClient(token=self.token, target=self.target)

class AlorConf:
    refresh_token = ''

class Broker:
    tinkoff = TinkoffConf()
    alor = AlorConf()


class Configuration:
    broker = Broker()

configuration = Configuration()