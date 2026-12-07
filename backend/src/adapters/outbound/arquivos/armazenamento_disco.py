"""Armazenamento local de evidências atrás da porta hexagonal do RF01."""
from __future__ import annotations

import asyncio
from pathlib import Path
from uuid import uuid4

from application.ports.outbound.armazenamento_arquivos import ArmazenamentoArquivos


class ArmazenamentoDisco(ArmazenamentoArquivos):
    def __init__(self, diretorio: str | Path) -> None:
        self._diretorio = Path(diretorio)

    async def salvar(self, conteudo: bytes, nome_original: str) -> str:
        extensao = Path(nome_original).suffix.lower()
        chave = f"{uuid4().hex}{extensao}"

        def _gravar() -> None:
            self._diretorio.mkdir(parents=True, exist_ok=True)
            temporario = self._diretorio / f".{chave}.tmp"
            temporario.write_bytes(conteudo)
            temporario.replace(self._diretorio / chave)

        await asyncio.to_thread(_gravar)
        return chave

    async def ler(self, chave: str) -> bytes | None:
        """Lê somente chaves relativas contidas no diretório configurado."""
        caminho = self._caminho_seguro(chave)
        if caminho is None:
            return None
        return await asyncio.to_thread(caminho.read_bytes)

    async def remover(self, chave: str) -> None:
        """Compensação: apaga só arquivos de chave válida dentro do diretório configurado."""
        caminho = self._caminho_seguro(chave)
        if caminho is not None:
            await asyncio.to_thread(caminho.unlink, missing_ok=True)

    def _caminho_seguro(self, chave: str) -> Path | None:
        """Arquivo existente da chave, ou ``None`` para chave vazia, absoluta, com diretórios ou que escapa da raiz."""
        if not chave:
            return None
        caminho_chave = Path(chave)
        if caminho_chave.is_absolute() or len(caminho_chave.parts) != 1 or caminho_chave.name != chave:
            return None

        base = self._diretorio.resolve()
        candidato = (base / caminho_chave).resolve()
        try:
            candidato.relative_to(base)
        except ValueError:
            return None
        if candidato == base or not candidato.is_file():
            return None
        return candidato
