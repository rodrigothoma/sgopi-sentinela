"""
Adapter de saída: GeradorNumeroSequencialSQLAlchemy (HEX-08).

Um contador por tipo e ano, cada tipo na sua tabela ``sequencias_*``, com upsert atômico
(``INSERT … ON CONFLICT DO UPDATE … RETURNING``), válido em PostgreSQL e SQLite ≥ 3.35.
O lock de linha do Postgres serializa reservas concorrentes do mesmo tipo e ano.
"""
from types import MappingProxyType

from sqlalchemy import TextClause, text
from sqlalchemy.ext.asyncio import AsyncSession

from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from domain.shared.numeracao import TipoNumeracao, formatar_numero

_TABELAS = MappingProxyType({
    TipoNumeracao.PROTOCOLO: "sequencias_protocolo",
    TipoNumeracao.INQUERITO: "sequencias_inquerito",
    TipoNumeracao.LAUDO: "sequencias_laudo",
    TipoNumeracao.MEDIDA_PROTETIVA: "sequencias_medida",
    TipoNumeracao.ORDEM_DESPACHO: "sequencias_ordem_despacho",
    TipoNumeracao.OFICIO: "sequencias_oficio",
})


def _upsert(tabela: str) -> TextClause:
    # O nome da tabela vem só do mapa fixo acima, nunca de entrada externa.
    return text(
        f"INSERT INTO {tabela} (ano, ultimo) VALUES (:ano, 1) "
        f"ON CONFLICT (ano) DO UPDATE SET ultimo = {tabela}.ultimo + 1 "
        "RETURNING ultimo"
    )


_UPSERTS = MappingProxyType({tipo: _upsert(tabela) for tipo, tabela in _TABELAS.items()})


class GeradorNumeroSequencialSQLAlchemy(GeradorNumeroSequencial):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def proximo(self, tipo: TipoNumeracao, ano: int) -> str:
        sequencial = (await self._session.execute(_UPSERTS[tipo], {"ano": ano})).scalar_one()
        return formatar_numero(tipo, ano, int(sequencial))
