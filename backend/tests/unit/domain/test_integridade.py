"""Formato de hash SHA-256 compartilhado por evidências e laudos."""
import hashlib

import pytest

from domain.shared.integridade import TAMANHO_HASH_SHA256, eh_hash_sha256

HASH_VALIDO = hashlib.sha256(b"sgopi").hexdigest()


def test_tamanho_do_hash_sha256_em_hexadecimal():
    assert TAMANHO_HASH_SHA256 == 64 == len(HASH_VALIDO)


@pytest.mark.parametrize("valor", [HASH_VALIDO, HASH_VALIDO.upper()])
def test_aceita_hash_hexadecimal_de_64_caracteres(valor: str) -> None:
    assert eh_hash_sha256(valor)


@pytest.mark.parametrize("valor", ["", "abc", HASH_VALIDO[:-1], "z" * 64, HASH_VALIDO + "0"])
def test_recusa_tamanho_ou_alfabeto_invalido(valor: str) -> None:
    assert not eh_hash_sha256(valor)
