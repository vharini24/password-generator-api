import math
import secrets
import string
from dataclasses import dataclass

LOWER = string.ascii_lowercase
UPPER = string.ascii_uppercase
DIGITS = string.digits
SYMBOLS = "!@#$%^&*()-_=+[]{};:,.?"

MIN_LENGTH, MAX_LENGTH, DEFAULT_LENGTH = 8, 128, 16


@dataclass(frozen=True)
class Generated:
    password: str
    length: int
    entropy_bits: float
    classes: list[str]


def generate(length: int = DEFAULT_LENGTH, lowercase: bool = True, uppercase: bool = True,
             digits: bool = True, symbols: bool = True) -> Generated:
    if not MIN_LENGTH <= length <= MAX_LENGTH:
        raise ValueError("length out of range")

    classes = []
    if lowercase:
        classes.append(("lower", LOWER))
    if uppercase:
        classes.append(("upper", UPPER))
    if digits:
        classes.append(("digit", DIGITS))
    if symbols:
        classes.append(("symbol", SYMBOLS))
    if not classes:
        raise ValueError("at least one character class must be enabled")
    alphabet = "".join(chars for _, chars in classes)

    # Rejection sampling: draw every position uniformly from the full alphabet and
    # redraw the whole password until each enabled class appears at least once.
    # No class is favoured and no shuffle is needed.
    while True:
        candidate = [secrets.choice(alphabet) for _ in range(length)]
        if all(any(ch in chars for ch in candidate) for _, chars in classes):
            break

    return Generated(
        password="".join(candidate),
        length=length,
        entropy_bits=round(length * math.log2(len(alphabet)), 1),
        classes=[name for name, _ in classes],
    )
