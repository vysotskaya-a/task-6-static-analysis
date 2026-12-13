from unittest import mock

import pytest

from ru.hse.OperationException import OperationException
from ru.hse.Account import Account
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.Client import Client
from ru.hse.IAuthorizationSource import IAuthorizationSource
from ru.hse.IAccountDataSource import IAccountDataSource


class TestServerlessClientIntegrationAuth:
    def setup_method(self):
        self.data_source = mock.create_autospec(IAccountDataSource)
        self.auth_source = mock.create_autospec(IAuthorizationSource)

    def test_client_login_correct_success(self, password):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, session_id
        )

        client = Client(self.auth_source, self.data_source)

        account = client.login(correct_login, password)

        assert account is not None, "Account is null after succeed login"
        assert (
            account.active_session == session_id
        ), "Active session incorrect after correct login"

    @pytest.mark.parametrize(
        "exception_code",
        [
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.NO_USER_INCORRECT_PASSWORD,
            OperationResponse.ALREADY_LOGGED,
        ],
    )
    def test_client_login_exceptions(self, password, exception_code):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            exception_code, session_id
        )

        client = Client(self.auth_source, self.data_source)

        with pytest.raises(OperationException) as excinfo:
            client.login(correct_login, password)

        assert (
            excinfo.value.response.code == exception_code
        ), "Exception code is not relevant to server answer"

    def test_client_logout_login_correct_success(self, password):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, session_id
        )
        self.auth_source.logout.return_value = OperationResponse(
            OperationResponse.SUCCEED, None
        )

        client = Client(self.auth_source, self.data_source)
        a = client.login(correct_login, password)
        client.logout(a)

        a = client.login(correct_login, password)

        assert (
            a is not None
        ), "Login - logout - login sequence needs to be succeed but it is not"

    def test_client_login_login_already_logged(self, password):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.side_effect = [
            OperationResponse(OperationResponse.SUCCEED, session_id),
            OperationResponse(OperationResponse.ALREADY_LOGGED, None),
        ]

        client = Client(self.auth_source, self.data_source)
        client.login(correct_login, password)

        with pytest.raises(OperationException) as excinfo:
            client.login(correct_login, password)

        exc = excinfo.value
        assert (
            exc.response.code == OperationResponse.ALREADY_LOGGED
        ), "Logout failed after succeed local login"

    def test_client_logout_not_logged_remote(self, password):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, session_id
        )
        self.auth_source.logout.return_value = OperationResponse(
            OperationResponse.NOT_LOGGED, None
        )

        client = Client(self.auth_source, self.data_source)
        a = client.login(correct_login, password)

        with pytest.raises(OperationException) as excinfo:
            client.logout(a)

        exc = excinfo.value

        assert (
            exc is not None
        ), "server returned not logged logout is not resulted by non-empty exeption"
        assert (
            exc.response is not None
        ), "server returned not logged logout causes null response"
        assert (
            exc.response.code == OperationResponse.NOT_LOGGED
        ), "server returned not logged logout causes non NOT LOGGER return code"

    def test_client_logout_not_logged_local(self):
        correct_login = "someLogin"
        session_id = 1
        client = Client(self.auth_source, self.data_source)
        a = Account(correct_login)
        a.active_session = session_id
        a.init_data_storage(self.data_source)

        with pytest.raises(OperationException) as exc_info:
            client.logout(a)

        exc = exc_info.value
        assert (
            exc is not None
        ), "not logged logout is not resulted by non-empty exeption"
        assert exc.response is not None, "not logged logout causes null response"
        assert (
            exc.response.code == OperationResponse.NOT_LOGGED
        ), "not logged logout causes non NOT LOGGER return code"

    def test_client_logout_logged_success(self, password):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, session_id
        )
        self.auth_source.logout.return_value = OperationResponse(
            OperationResponse.SUCCEED, None
        )

        client = Client(self.auth_source, self.data_source)
        a = client.login(correct_login, password)

        result = client.logout(a)

        assert result is True, "Logout not succeed but it tends to be so"

    @pytest.mark.parametrize(
        "exception_code",
        [
            OperationResponse.CONNECTION_ERROR,
            OperationResponse.UNDEFINED_ERROR,
        ],
    )
    def test_client_logout_exceptions(self, password, exception_code):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, session_id
        )
        self.auth_source.logout.return_value = OperationResponse(exception_code, None)

        client = Client(self.auth_source, self.data_source)
        a = client.login(correct_login, password)

        with pytest.raises(OperationException) as exc_info:
            client.logout(a)

        exc = exc_info.value
        assert (
            exc.response is not None
        ), "Exception responce object is null after incorrect login"
        assert (
            exc.response.code == exception_code
        ), "Exception code is not relevant to server answer"

    def test_client_double_logout_logged_success(self, password):
        correct_login = "someLogin"
        session_id = 1

        self.auth_source.login.return_value = OperationResponse(
            OperationResponse.SUCCEED, session_id
        )
        self.auth_source.logout.side_effect = [
            OperationResponse(OperationResponse.SUCCEED, None),
            OperationResponse(OperationResponse.NOT_LOGGED, None),
        ]

        client = Client(self.auth_source, self.data_source)
        account = client.login(correct_login, password)
        client.logout(account)

        with pytest.raises(OperationException) as exc_info:
            client.logout(account)

        exc = exc_info.value

        assert (
            exc is not None
        ), "second attempt logout is not resulted by non-empty exeption"
        assert exc.response is not None, "second attempt logout causes null response"
        assert (
            exc.response.code == OperationResponse.NOT_LOGGED
        ), "second attempt logout causes non NOT LOGGER return code"
