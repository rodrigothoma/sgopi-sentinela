"""Porta de saída para armazenamento durável de arquivos (evidências e laudos)."""
from abc import ABC, abstractmethod


class ArmazenamentoArquivos(ABC):
    @abstractmethod
    async def salvar(self, conteudo: bytes, nome_original: str) -> str:
        """Persiste o conteúdo e devolve uma chave interna opaca."""
        ...

    @abstractmethod
    async def ler(self, chave: str) -> bytes | None:
        """Recupera o conteúdo pela chave opaca ou ``None`` se não existir/for inválida."""
        ...

    @abstractmethod
    async def remover(self, chave: str) -> None:
        """Apaga o arquivo da chave; chave ausente ou inválida é ignorada.

        Uso exclusivo de compensação: desfaz uma gravação cuja transação de banco falhou
        (o registro nunca chegou a existir). Arquivo de registro confirmado não é apagado (RNF03).
        """
        ...
