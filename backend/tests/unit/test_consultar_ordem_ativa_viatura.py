"""Testes unitários de ConsultarOrdemAtivaViatura (RF02 / D1)."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from application.use_cases.viatura.consultar_ordem_ativa_viatura import ConsultarOrdemAtivaViatura
from domain.despacho.entity import OrdemDeDespacho
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.shared.geo import Coordenada
from domain.viatura.entity import Viatura
from tests.fakes.despacho_fake import RepositorioOrdemDespachoFake
from tests.fakes.repositorio_ocorrencia_fake import RepositorioOcorrenciaFake
from tests.fakes.repositorio_viatura_fake import RepositorioViaturaFake

AGORA = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)


def _ocorrencia() -> Ocorrencia:
    return Ocorrencia(
        agente_policial_id=uuid4(),
        natureza="Roubo",
        descricao="Subtração de bolsa mediante grave ameaça em via pública.",
        localizacao="Av. Brasil, 500 — Alegrete/RS",
        coordenada=Coordenada(latitude=-29.7833, longitude=-55.7919),
        data_hora_fato=AGORA - timedelta(minutes=30),
        numero_protocolo="BO-2026-000456",
        criada_em=AGORA,
        envolvidos=[Envolvido(nome="Maria Silva", tipo=TipoEnvolvido.VITIMA)],
    )


async def test_retorna_none_quando_viatura_nao_tem_ordem_ativa() -> None:
    viaturas = RepositorioViaturaFake()
    ordens = RepositorioOrdemDespachoFake()
    ocorrencias = RepositorioOcorrenciaFake()
    v = Viatura(prefixo="VTR-01", placa="IAB1A23")
    await viaturas.salvar(v)

    uc = ConsultarOrdemAtivaViatura(viaturas, ordens, ocorrencias)
    assert await uc.executar(v.id) is None


async def test_retorna_destino_da_ordem_ativa() -> None:
    viaturas = RepositorioViaturaFake()
    ordens = RepositorioOrdemDespachoFake()
    ocorrencias = RepositorioOcorrenciaFake()
    v = Viatura(prefixo="VTR-01", placa="IAB1A23")
    o = _ocorrencia()
    await viaturas.salvar(v)
    await ocorrencias.salvar(o)
    ordem = OrdemDeDespacho(
        numero="OD-2026-000010",
        ocorrencia_id=o.id,
        viatura_id=v.id,
        operador_id=uuid4(),
        criada_em=AGORA,
        observacoes="Suspeito fugiu a pé",
        apoio=True,
    )
    await ordens.salvar(ordem)

    uc = ConsultarOrdemAtivaViatura(viaturas, ordens, ocorrencias)
    saida = await uc.executar(v.id)
    assert saida is not None
    assert saida.numero_ordem == "OD-2026-000010"
    assert saida.numero_protocolo == "BO-2026-000456"
    assert saida.natureza == "Roubo"
    assert saida.localizacao == "Av. Brasil, 500 — Alegrete/RS"
    assert saida.latitude == -29.7833
    assert saida.longitude == -55.7919
    assert saida.observacoes == "Suspeito fugiu a pé"
    assert saida.apoio is True


async def test_viatura_inexistente_lanca_nao_encontrada() -> None:
    uc = ConsultarOrdemAtivaViatura(
        RepositorioViaturaFake(), RepositorioOrdemDespachoFake(), RepositorioOcorrenciaFake()
    )
    with pytest.raises(EntidadeNaoEncontradaError):
        await uc.executar(uuid4())


async def test_retorna_none_quando_ocorrencia_da_ordem_nao_existe() -> None:
    viaturas = RepositorioViaturaFake()
    ordens = RepositorioOrdemDespachoFake()
    ocorrencias = RepositorioOcorrenciaFake()
    v = Viatura(prefixo="VTR-01", placa="IAB1A23")
    await viaturas.salvar(v)
    await ordens.salvar(
        OrdemDeDespacho(
            numero="OD-2026-000011",
            ocorrencia_id=uuid4(),
            viatura_id=v.id,
            operador_id=uuid4(),
            criada_em=AGORA,
        )
    )

    uc = ConsultarOrdemAtivaViatura(viaturas, ordens, ocorrencias)
    assert await uc.executar(v.id) is None
