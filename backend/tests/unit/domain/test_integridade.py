"""Testes da constante compartilhada de integridade criptográfica (SHA-256)."""
import hashlib

from domain.shared.integridade import TAMANHO_HASH_SHA256


def test_tamanho_hash_sha256_corresponde_ao_hexdigest_da_hashlib():
    assert TAMANHO_HASH_SHA256 == len(hashlib.sha256(b"").hexdigest()) == 64
