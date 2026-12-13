from secrets import token_hex

import pytest


@pytest.fixture
def password():
    return token_hex(8)
