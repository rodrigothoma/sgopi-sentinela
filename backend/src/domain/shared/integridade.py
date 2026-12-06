"""
Constantes de integridade criptográfica compartilhadas pelos agregados (RNF03). Puro Python.

Cada entidade mantém a própria validação (alfabeto aceito, normalização, mensagem
e chave i18n); aqui fica só o fato comum a todas.
"""

# Representação hexadecimal de um digest SHA-256: 32 bytes → 64 caracteres.
TAMANHO_HASH_SHA256 = 64
