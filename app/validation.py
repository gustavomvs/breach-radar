import re

from fastapi import HTTPException, status

NAME_RE = re.compile(r"^[A-Za-z0-9.\-]+$")


def validate_breach_name(name: str) -> str:
    if not NAME_RE.fullmatch(name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Nome de breach invalido: '{name}'. "
                "Use apenas letras, digitos, '.' e '-'."
            ),
        )
    return name
