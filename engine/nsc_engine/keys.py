import re

from .models import KeyValidation


KEY_LINE = re.compile(r"^([A-Za-z0-9_]+)\s*=\s*([0-9A-Fa-f]+)$")


def validate_key_text(text: str) -> KeyValidation:
    key_names = []
    errors = []

    for line_number, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        match = KEY_LINE.fullmatch(line)
        if match is None:
            errors.append("line %d is not a valid key assignment" % line_number)
            continue
        key_names.append(match.group(1))

    if "header_key" not in key_names:
        errors.append("missing required key: header_key")

    return KeyValidation(
        syntax_valid=not errors,
        key_names=tuple(key_names),
        errors=tuple(errors),
    )
