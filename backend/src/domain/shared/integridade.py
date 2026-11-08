"""Formato dos hashes de integridade (RNF03): evidências e laudos guardam o SHA-256 em hexadecimal."""

TAMANHO_HASH_SHA256 = 64
_DIGITOS_HEXADECIMAIS = frozenset("0123456789abcdef")


def eh_hash_sha256(valor: str) -> bool:
    """Diz se `valor` é um SHA-256 hexadecimal (64 dígitos, sem diferenciar maiúsculas)."""
    return len(valor) == TAMANHO_HASH_SHA256 and set(valor.lower()) <= _DIGITOS_HEXADECIMAIS
