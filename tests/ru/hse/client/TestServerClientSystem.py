import os
import socket
import time
from pathlib import Path
from shutil import which
from subprocess import PIPE, Popen, TimeoutExpired  # nosec B404
from uuid import uuid4

import pytest
import requests

from ru.hse.client.Client import Client


def _wait_for_server(process: Popen, url: str) -> None:
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Server exited with code {process.returncode}")
        try:
            response = requests.get(url, timeout=0.5)
            response.raise_for_status()
        except requests.RequestException:
            time.sleep(0.1)
            continue
        if "/register" in response.text:
            return
        raise RuntimeError("Unexpected server on the test port")
    raise RuntimeError(f"Server did not start at {url} within 12s")


@pytest.fixture(scope="module")
def server_for_tests(tmp_path_factory):
    server_url = os.getenv("SERVER_URL")
    if server_url:
        yield server_url
        return

    java = which("java")
    if java is None:
        raise RuntimeError("Java is required to run the test server")
    jar = Path(__file__).resolve().parents[4] / "server" / "HomeTask04Java.jar"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]

    with Popen(  # nosec B603
        [str(Path(java).resolve()), "-jar", str(jar), str(port)],
        cwd=tmp_path_factory.mktemp("server"),
        stdin=PIPE,
        text=True,
    ) as process:
        try:
            url = f"http://127.0.0.1:{port}"
            _wait_for_server(process, url)
            yield url
        finally:
            try:
                process.communicate("stop\n", timeout=5)
            except TimeoutExpired:
                process.kill()
                process.communicate()


@pytest.fixture
def client(server_for_tests):
    return Client(server_for_tests, None)


class TestServerClientSystem:
    def test_client_register_success(self, password, client):
        login = f"register_{uuid4().hex}"
        account = client.register(login, password)

        assert account is not None
        assert type(account.active_session) is int
        logged_out = client.logout(account)
        assert logged_out

    def test_client_login_success(self, password, client):
        login = f"relogin_{uuid4().hex}"
        account = client.register(login, password)
        logged_out = client.logout(account)
        assert logged_out

        account = client.login(login, password)

        assert account is not None
        assert type(account.active_session) is int
        logged_out = client.logout(account)
        assert logged_out

    def test_balance_after_deposit_and_withdrawal(self, password, client):
        account = client.register(f"balance_{uuid4().hex}", password)
        initial = client.get_balance(account)
        assert client.deposit(account, 10.5) == initial + 10.5
        assert client.withdraw(account, 3.25) == initial + 7.25
        assert client.get_balance(account) == initial + 7.25
        assert client.logout(account)
