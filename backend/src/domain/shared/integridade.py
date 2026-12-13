"""
Constantes de integridade criptográfica compartilhadas pelos agregados (RNF03). Puro Python.

Cada entidade mantém a própria validação (alfabeto aceito, normalização, mensagem
e chave i18n); aqui fica só o fato comum a todas.
"""

# Representação hexadecimal de um digest SHA-256: 32 bytes → 64 caracteres.
TAMANHO_HASH_SHA256 = 64


def eh_hash_sha256(valor: str) -> bool:
    """Digest SHA-256 em hexadecimal: 64 caracteres de 0-9/a-f (maiúsculas aceitas, sem normalizar)."""
    return len(valor) == TAMANHO_HASH_SHA256 and all(c in "0123456789abcdef" for c in valor.lower())
