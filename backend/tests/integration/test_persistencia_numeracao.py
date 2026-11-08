"""Adaptador único de numeração: um contador por tipo de documento e por ano, com UPSERT atômico."""
import pytest

from adapters.outbound.persistence.gerador_numero_sequencial_sqlalchemy import GeradorNumeroSequencialSQLAlchemy
from domain.shared.numeracao import TipoNumeracao


@pytest.mark.parametrize("tipo", list(TipoNumeracao))
async def test_cada_tipo_tem_contador_proprio_por_ano(session, tipo: TipoNumeracao) -> None:
    gerador = GeradorNumeroSequencialSQLAlchemy(session)
    prefixo = tipo.value

    assert await gerador.proximo(tipo, 2026) == f"{prefixo}-2026-000001"
    assert await gerador.proximo(tipo, 2026) == f"{prefixo}-2026-000002"
    assert await gerador.proximo(tipo, 2027) == f"{prefixo}-2027-000001"


async def test_tipos_nao_compartilham_sequencia(session) -> None:
    gerador = GeradorNumeroSequencialSQLAlchemy(session)

    await gerador.proximo(TipoNumeracao.LAUDO, 2026)
    await gerador.proximo(TipoNumeracao.LAUDO, 2026)

    assert await gerador.proximo(TipoNumeracao.MEDIDA_PROTETIVA, 2026) == "MP-2026-000001"
