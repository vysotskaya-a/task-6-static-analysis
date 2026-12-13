import math
from unittest.mock import Mock, patch

import pytest
import requests

from ru.hse.Account import Account
from ru.hse.OperationException import OperationException
from ru.hse.OperationResponse import OperationResponse
from ru.hse.client.ApiClient import ApiClient
from ru.hse.client.Client import Client


@pytest.mark.parametrize(
    ("value", "payload"),
    [
        (
            -2,
            "rO0ABXNyAA5qYXZhLmxhbmcuTG9uZzuL5JDMjyPfAgABSgAFdmFsdWV4cgAQamF2"
            "YS5sYW5nLk51bWJlcoaslR0LlOCLAgAAeHD//////////g==",
        ),
        (
            3.25,
            "rO0ABXNyABBqYXZhLmxhbmcuRG91YmxlgLPCSilr+wQCAAFEAAV2YWx1ZXhyABBq"
            "YXZhLmxhbmcuTnVtYmVyhqyVHQuU4IsCAAB4cEAKAAAAAAAA",
        ),
    ],
)
def test_java_number(value, payload):
    wire = f"0|2|{payload}"
    response = OperationResponse.from_string(wire)
    assert response.body == value
    assert response.to_result_string() == wire


@pytest.mark.parametrize("wire", ["", "-1", "0|1", "0|2|!", "0|2|YQ==", "0|4|a"])
def test_malformed_response(wire):
    response = OperationResponse.from_string(wire)
    assert response.code == OperationResponse.UNDEFINED_ERROR
    assert response.body == wire


def test_nested_response_preserves_text_delimiters():
    wire = "4|3|5|1|a|b"
    error = OperationException(OperationResponse.from_string(wire))
    assert error.to_result_string() == wire
    assert "UNDEFINED ERROR[a|b]" in str(error)


@pytest.mark.parametrize("session", [None, False, True, 0.0, "0"])
def test_invalid_session_is_not_cached(session, password):
    auth = Mock()
    server_response = OperationResponse(OperationResponse.SUCCEED, session)
    auth.login.return_value = server_response
    manager = Client(auth, Mock()).get_account_manager()
    assert manager.login("user", password) is None
    assert not manager.active_accounts
    (error,) = manager.get_exceptions()
    assert error.response.code == OperationResponse.INCORRECT_RESPONSE
    assert error.response.body is server_response


def test_error_body_cannot_authorize_user(password):
    auth = Mock()
    auth.login.return_value = OperationResponse(
        OperationResponse.NO_USER_INCORRECT_PASSWORD, Account("user")
    )
    client = Client(auth, Mock())
    with pytest.raises(OperationException) as exc:
        client.login("user", password)
    assert exc.value.response.code == OperationResponse.NO_USER_INCORRECT_PASSWORD
    assert not client.get_account_manager().active_accounts


def test_duplicate_registration_and_zero_session(password):
    auth = Mock()
    auth.register.return_value = OperationResponse(OperationResponse.SUCCEED, 0)
    auth.logout.return_value = OperationResponse(OperationResponse.SUCCEED)
    client = Client(auth, Mock())
    account = client.register("user", password)
    with pytest.raises(OperationException) as exc:
        client.register("user", password)
    assert exc.value.response.code == OperationResponse.ALREADY_INITIATED
    auth.register.assert_called_once_with("user", f"encoded_{password}")
    snapshot = client.get_account_manager().get_exceptions()
    snapshot.clear()
    assert len(client.get_account_manager().get_exceptions()) == 1
    assert client.logout(account)
    auth.logout.assert_called_once_with("user", 0)


def test_balance_requires_double():
    data = Mock()
    data.get_balance.return_value = OperationResponse(OperationResponse.SUCCEED, "3.25")
    account = Account("user")
    account.active_session = 1
    account.init_data_storage(data)
    assert math.isnan(Client.get_balance(account))


def test_timeout_is_connection_error():
    with patch("requests.post", side_effect=requests.Timeout) as post:
        response = ApiClient("https://example.test/").deposit("user", 2, 1.5)
    assert response.code == OperationResponse.CONNECTION_ERROR
    post.assert_called_once_with(
        "https://example.test/account/deposit",
        json={"login": "user", "session": 2, "amount": 1.5},
        timeout=5,
    )


def test_ping_uses_retry_count():
    with patch("icmplib.ping", return_value=Mock(is_alive=True)) as ping:
        assert ApiClient("https://example.test").ping("example.test", 3)
    ping.assert_called_once_with("example.test", count=3, timeout=2, privileged=False)
