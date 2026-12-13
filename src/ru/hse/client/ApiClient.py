import icmplib
import requests

from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationResponse import OperationResponse


class ApiClient(IAccountDataSource, IAuthorizationSource):
    def __init__(self, url: str) -> None:
        self.connection_uri = url.rstrip("/")

    def _post(self, path: str, **data: str | float) -> OperationResponse:
        try:
            response = requests.post(
                f"{self.connection_uri}/{path}", json=data, timeout=5
            )
            response.raise_for_status()
        except (requests.ConnectionError, requests.Timeout) as exc:
            return OperationResponse(OperationResponse.CONNECTION_ERROR, str(exc))
        except requests.RequestException as exc:
            return OperationResponse(OperationResponse.UNDEFINED_ERROR, str(exc))
        return OperationResponse.from_string(response.text)

    def withdraw(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "account/withdraw", login=login, session=session, amount=balance
        )

    def deposit(self, login: str, session: int, balance: float) -> OperationResponse:
        return self._post(
            "account/deposit", login=login, session=session, amount=balance
        )

    def get_balance(self, login: str, session: int) -> OperationResponse:
        return self._post("account/balance", login=login, session=session)

    def register(self, login: str, password: str) -> OperationResponse:
        return self._post("register", login=login, password=password)

    def login(self, login: str, password: str) -> OperationResponse:
        return self._post("login", login=login, password=password)

    def logout(self, login: str, active_session: int) -> OperationResponse:
        return self._post("account/logout", login=login, session=active_session)

    def ping(self, host: str, retry_count: int) -> bool:
        try:
            result = icmplib.ping(
                host, count=max(1, retry_count), timeout=2, privileged=False
            )
        except (icmplib.ICMPLibError, OSError):
            return False
        return result.is_alive
