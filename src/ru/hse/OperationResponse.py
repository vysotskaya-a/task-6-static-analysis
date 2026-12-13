import base64
import struct

# ObjectOutputStream записывает описание класса перед 8 байтами значения.
# В режиме 2 сервер передаёт только Long (сессия) и Double (баланс).
_NUMBER = b"xr\x00\x10java.lang.Number\x86\xac\x95\x1d\x0b\x94\xe0\x8b\x02\x00\x00xp"
_LONG = (
    b"\xac\xed\x00\x05sr\x00\x0ejava.lang.Long"
    b"\x3b\x8b\xe4\x90\xcc\x8f\x23\xdf\x02\x00\x01J\x00\x05value" + _NUMBER
)
_DOUBLE = (
    b"\xac\xed\x00\x05sr\x00\x10java.lang.Double"
    b"\x80\xb3\xc2\x4a\x29\x6b\xfb\x04\x02\x00\x01D\x00\x05value" + _NUMBER
)


def _encode_number(value: object) -> str:
    if isinstance(value, float):
        data = _DOUBLE + struct.pack(">d", value)
    elif isinstance(value, int) and not isinstance(value, bool):
        data = _LONG + struct.pack(">q", value)
    else:
        raise TypeError("Expected a Java Long or Double")
    return base64.b64encode(data).decode("ascii")


def _decode_number(text: str) -> int | float:
    data = base64.b64decode(text, validate=True)
    header, value = data[:-8], data[-8:]
    if header == _LONG:
        return struct.unpack(">q", value)[0]
    if header == _DOUBLE:
        return struct.unpack(">d", value)[0]
    raise ValueError("Invalid Java number")


class OperationResponse:
    SUCCEED = 0
    ALREADY_LOGGED = 1
    NOT_LOGGED = 2
    NO_USER_INCORRECT_PASSWORD = 3
    INCORRECT_RESPONSE = 4
    UNDEFINED_ERROR = 5
    INCORRECT_SESSION = 6
    NO_MONEY = 7
    ENCODING_ERROR = 8
    ALREADY_INITIATED = 9
    NULL_ARGUMENT = 10
    CONNECTION_ERROR = 11

    def __init__(self, code: int, body: object = None) -> None:
        self.code = code
        self.body = body

    def to_result_string(self) -> str:
        if self.body is None:
            return str(self.code)
        if isinstance(self.body, str):
            return f"{self.code}|1|{self.body}"
        if isinstance(self.body, OperationResponse):
            return f"{self.code}|3|{self.body.to_result_string()}"
        return f"{self.code}|2|{_encode_number(self.body)}"

    @classmethod
    def from_string(cls, string: str) -> "OperationResponse":
        try:
            fields = string.split("|", 2)
            code = int(fields[0])
            if code < 0:
                return cls(cls.UNDEFINED_ERROR, string)
            if len(fields) == 1:
                return cls(code)
            _, mode, value = fields
            if mode == "1":
                return cls(code, value)
            if mode == "2":
                return cls(code, _decode_number(value))
            if mode == "3":
                return cls(code, cls.from_string(value))
        except (ValueError, RecursionError):
            return cls(cls.UNDEFINED_ERROR, string)
        return cls(cls.UNDEFINED_ERROR, string)

    @classmethod
    def code_to_error_message(cls, code: int) -> str:
        messages = {
            cls.SUCCEED: "SUCCEED",
            cls.ALREADY_LOGGED: "ALREADY LOGGED OR REGISTERED",
            cls.NOT_LOGGED: "NOT LOGGED",
            cls.NO_USER_INCORRECT_PASSWORD: "INCORRECT PASSWORD OR NO SUCH USER",
            cls.INCORRECT_RESPONSE: "INCORRECT RESPONCE",
            cls.UNDEFINED_ERROR: "UNDEFINED ERROR",
            cls.INCORRECT_SESSION: "INCORRECT SESSION NUMBER",
            cls.NO_MONEY: "NOT ENOUGH MONEYS ON BALANCE",
            cls.ENCODING_ERROR: "ENCODING CANNOT BE MADE",
            cls.ALREADY_INITIATED: "ACCOUNT WAS ALREADY INITIATED",
            cls.NULL_ARGUMENT: "Null argument is prohibited",
            cls.CONNECTION_ERROR: "No connection to server",
        }
        return messages.get(code, f"CODE_{code}")

    def __str__(self) -> str:
        message = self.code_to_error_message(self.code)
        if self.body is None:
            return message
        return f"{message}[{self.body}]"
