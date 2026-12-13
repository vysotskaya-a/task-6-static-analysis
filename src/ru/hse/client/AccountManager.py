from threading import Lock

from ru.hse.Account import Account
from ru.hse.IAccountDataSource import IAccountDataSource
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse


class AccountManager:
    def __init__(
        self,
        serv: IAuthorizationSource | None,
        server_accounts_data: IAccountDataSource | None,
    ) -> None:
        self.active_accounts: dict[str, Account] = {}
        self.exceptions_list: list[OperationException] = []
        self.accounts_lock = Lock()
        self.exceptions_lock = Lock()
        self._initialized = False
        self.init(serv, server_accounts_data)

    def init(
        self,
        auth_source: IAuthorizationSource | None,
        data_source: IAccountDataSource | None,
    ) -> None:
        if self._initialized:
            raise OperationException(
                OperationResponse(OperationResponse.ALREADY_INITIATED)
            )
        if auth_source is None or data_source is None:
            raise OperationException(OperationResponse(OperationResponse.NULL_ARGUMENT))
        self.server_auth_data = auth_source
        self.server_accounts_data = data_source
        self._initialized = True

    @staticmethod
    def get_encoded_password(password: str | None = None) -> str | None:
        return f"encoded_{password}" if password else None

    def register(self, login: str | None, password: str | None) -> Account | None:
        return self._authenticate(login, password, registering=True)

    def login(self, login: str | None, password: str | None) -> Account | None:
        return self._authenticate(login, password, registering=False)

    def _authenticate(
        self, login: str | None, password: str | None, *, registering: bool
    ) -> Account | None:
        encoded = self.get_encoded_password(password)
        if not login or encoded is None:
            self._record(OperationResponse(OperationResponse.NULL_ARGUMENT))
            return None

        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if active is not None:
                self._record_duplicate(active, registering)
                return None

            call = self.call_register if registering else self.call_login
            response = call(login, encoded)
            if response.code != OperationResponse.SUCCEED or not isinstance(
                response.body, Account
            ):
                self._record(response)
                return None
            self.active_accounts[login] = response.body
            return response.body

    def _record_duplicate(self, active: Account, registering: bool) -> None:
        if registering:
            self._record(OperationResponse(OperationResponse.ALREADY_INITIATED))
        else:
            self._record(
                OperationResponse(
                    OperationResponse.ALREADY_LOGGED, active.active_session
                )
            )

    def _session_response(
        self, login: str, response: OperationResponse, expected_errors: tuple[int, ...]
    ) -> OperationResponse:
        if response.code in (
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            *expected_errors,
        ):
            return response

        session = response.body
        if (
            response.code != OperationResponse.SUCCEED
            or not isinstance(session, int)
            or isinstance(session, bool)
        ):
            return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)
        account = Account(login)
        account.active_session = session
        account.init_data_storage(self.server_accounts_data)
        return OperationResponse(OperationResponse.SUCCEED, account)

    def call_register(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.register(login, password)
        return self._session_response(
            login,
            response,
            (OperationResponse.ALREADY_INITIATED, OperationResponse.ALREADY_LOGGED),
        )

    def call_login(self, login: str, password: str) -> OperationResponse:
        response = self.server_auth_data.login(login, password)
        return self._session_response(
            login,
            response,
            (
                OperationResponse.NO_USER_INCORRECT_PASSWORD,
                OperationResponse.ALREADY_LOGGED,
            ),
        )

    def call_logout(self, account: Account) -> OperationResponse:
        session = account.get_active_session()
        if session is None:
            return OperationResponse(OperationResponse.NOT_LOGGED)
        response = self.server_auth_data.logout(account.get_login(), session)
        if response.code in (
            OperationResponse.SUCCEED,
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
            OperationResponse.NOT_LOGGED,
            OperationResponse.INCORRECT_SESSION,
        ):
            return response
        return OperationResponse(OperationResponse.INCORRECT_RESPONSE, response)

    def logout(self, account: Account | None) -> bool:
        if account is None or not account.get_login():
            self._record(OperationResponse(OperationResponse.NULL_ARGUMENT))
            return False
        login = account.get_login()
        with self.accounts_lock:
            active = self.active_accounts.get(login)
            if active is None:
                self._record(OperationResponse(OperationResponse.NOT_LOGGED))
                return False
            response = self.call_logout(active)
            if response.code != OperationResponse.SUCCEED:
                self._record(response)
                return False
            del self.active_accounts[login]
            return True

    def _record(self, response: OperationResponse) -> None:
        with self.exceptions_lock:
            self.exceptions_list.append(OperationException(response))

    def get_exceptions(self) -> list[OperationException]:
        with self.exceptions_lock:
            return self.exceptions_list.copy()
