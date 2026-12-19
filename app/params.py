import re
from dataclasses import dataclass

from starlette.datastructures import QueryParams

from .generator import DEFAULT_LENGTH, MAX_LENGTH, MIN_LENGTH

ALLOWED = ("length", "lowercase", "uppercase", "digits", "symbols")
_LENGTH_RE = re.compile(r"[0-9]{1,6}")  # ASCII digits only, no sign, no spaces
_BOOLS = {"true": True, "1": True, "false": False, "0": False}


class ParamError(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message


@dataclass(frozen=True)
class Params:
    length: int
    lowercase: bool
    uppercase: bool
    digits: bool
    symbols: bool


def parse(query: QueryParams) -> Params:
    keys = [k for k, _ in query.multi_items()]
    if any(k not in ALLOWED for k in keys):
        raise ParamError("INVALID_PARAMETER", "unknown parameter; allowed: " + ", ".join(ALLOWED))
    if len(keys) != len(set(keys)):
        raise ParamError("INVALID_PARAMETER", "each parameter may be given only once")

    length = DEFAULT_LENGTH
    if "length" in query:
        raw = query["length"]
        if not _LENGTH_RE.fullmatch(raw) or not MIN_LENGTH <= int(raw) <= MAX_LENGTH:
            raise ParamError("INVALID_LENGTH",
                             f"length must be an integer from {MIN_LENGTH} to {MAX_LENGTH}")
        length = int(raw)

    def flag(name: str) -> bool:
        if name not in query:
            return True
        value = _BOOLS.get(query[name].lower())
        if value is None:
            raise ParamError("INVALID_PARAMETER", f"{name} must be true or false")
        return value

    lowercase = flag("lowercase")
    uppercase = flag("uppercase")
    digits = flag("digits")
    symbols = flag("symbols")
    if not (lowercase or uppercase or digits or symbols):
        raise ParamError("INVALID_PARAMETER", "at least one character class must be enabled")

    return Params(length, lowercase, uppercase, digits, symbols)
