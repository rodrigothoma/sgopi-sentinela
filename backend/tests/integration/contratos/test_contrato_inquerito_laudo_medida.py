"""Contrato de concorrência otimista (RNF03) para inquérito (RF06), laudo (RF07) e medida protetiva (RF09).

A mesma bateria roda contra a fake e contra o repositório SQLAlchemy de cada agregado (LSP).
O SQLite dos testes não aplica chaves estrangeiras: os vínculos com ocorrência e inquérito
usam UUIDs avulsos, e só os usuários (``IDS``) existem de fato.
"""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import uuid4

import pytest

from adapters.outbound.persistence.inquerito_repositorio_sqlalchemy import InqueritoRepositorioSQLAlchemy
from adapters.outbound.persistence.laudo_repositorio_sqlalchemy import LaudoRepositorioSQLAlchemy
from adapters.outbound.persistence.medida_protetiva_repositorio_sqlalchemy import MedidaProtetivaRepositorioSQLAlchemy
from domain.inquerito.entity import Inquerito
from domain.laudo.entity import LaudoPericial, TipoPericia
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.shared.exceptions import ConflitoError
from tests.fakes.repositorio_inquerito_fake import RepositorioInqueritoFake
from tests.fakes.repositorio_laudo_fake import RepositorioLaudoPericialFake
from tests.fakes.repositorio_medida_fake import RepositorioMedidaProtetivaFake
from tests.integration.conftest import IDS
from tests.integration.contratos.conftest import IMPLEMENTACOES, sessoes_fake, sessoes_sqlalchemy

AGORA = datetime(2026, 11, 9, 12, 0, tzinfo=UTC)
DELEGADO = IDS["delegado"]
PERITO = IDS["perito"]


@dataclass(frozen=True)
class Agregado:
    """Como criar, alterar e comparar um agregado versionado na bateria de contrato."""

    fake: Callable[[], Any]
    sqlalchemy: Callable[[Any], Any]
    criar: Callable[[], Any]
    alterar: Callable[[Any], None]
    alterar_concorrente: Callable[[Any], None]
    estado: Callable[[Any], tuple[Any, ...]]


INQUERITO = Agregado(
    fake=RepositorioInqueritoFake,
    sqlalchemy=InqueritoRepositorioSQLAlchemy,
    criar=lambda: Inquerito.instaurar(
        numero="IP-2026-000001", ementa="Série de furtos no centro da cidade", delegado_id=DELEGADO, instante=AGORA
    ),
    alterar=lambda i: i.concluir("Autoria e materialidade comprovadas.", AGORA),
    alterar_concorrente=lambda i: i.arquivar("Ausência de elementos mínimos de autoria.", AGORA),
    estado=lambda i: (i.numero, i.status, i.relatorio_final, i.motivo_arquivamento, i.versao),
)

LAUDO = Agregado(
    fake=RepositorioLaudoPericialFake,
    sqlalchemy=LaudoRepositorioSQLAlchemy,
    criar=lambda: LaudoPericial.solicitar(
        numero_referencia="LP-2026-000001",
        tipo_pericia=TipoPericia.BALISTICA,
        descricao_solicitacao="Exame de eficiência do revólver apreendido.",
        solicitante_id=DELEGADO,
        instante=AGORA,
        inquerito_id=uuid4(),
    ),
    alterar=lambda laudo: laudo.iniciar_analise(PERITO, AGORA),
    alterar_concorrente=lambda laudo: laudo.iniciar_analise(DELEGADO, AGORA),
    estado=lambda laudo: (laudo.numero_referencia, laudo.status, laudo.perito_id, laudo.versao),
)

MEDIDA = Agregado(
    fake=RepositorioMedidaProtetivaFake,
    sqlalchemy=MedidaProtetivaRepositorioSQLAlchemy,
    criar=lambda: MedidaProtetiva.conceder(
        numero_referencia="MP-2026-000001",
        ocorrencia_id=uuid4(),
        delegado_id=DELEGADO,
        vitima_id=uuid4(),
        agressor_id=uuid4(),
        tipos_restricao=["PROIBICAO_DE_CONTATO"],
        data_inicio=date(2026, 11, 9),
        prazo_dias=90,
        instante=AGORA,
    ),
    alterar=lambda m: m.renovar(30, "Persistência do risco à vítima.", AGORA),
    alterar_concorrente=lambda m: m.revogar("Agressor mudou de cidade.", AGORA),
    estado=lambda m: (m.numero_referencia, m.status, m.prazo_dias, m.motivo_revogacao, m.versao),
)

AGREGADOS = pytest.mark.parametrize("agregado", [INQUERITO, LAUDO, MEDIDA], ids=["inquerito", "laudo", "medida"])


@pytest.fixture
def sessoes(request, implementacao, agregado):
    if implementacao == "fake":
        return sessoes_fake(agregado.fake())
    request.getfixturevalue("usuarios")
    return sessoes_sqlalchemy(request.getfixturevalue("session_factory"), agregado.sqlalchemy)


async def _gravar(sessoes, entidade) -> None:
    async with sessoes() as s:
        await s.repo.salvar(entidade)
        await s.commit()


@IMPLEMENTACOES
@AGREGADOS
async def test_round_trip_devolve_copia_isolada(sessoes, agregado):
    original = agregado.criar()
    await _gravar(sessoes, original)
    async with sessoes() as s:
        lida = await s.repo.buscar_por_id(original.id)

    assert lida is not original
    assert agregado.estado(lida) == agregado.estado(original)
    assert lida.versao == 1


@IMPLEMENTACOES
@AGREGADOS
async def test_salvar_sem_alteracao_e_aceito(sessoes, agregado):
    original = agregado.criar()
    await _gravar(sessoes, original)
    async with sessoes() as s:
        lida = await s.repo.buscar_por_id(original.id)
        await s.repo.salvar(lida)


@IMPLEMENTACOES
@AGREGADOS
async def test_alteracoes_sequenciais_sao_aceitas(sessoes, agregado):
    original = agregado.criar()
    await _gravar(sessoes, original)
    async with sessoes() as s:
        lida = await s.repo.buscar_por_id(original.id)
        agregado.alterar(lida)
        await s.repo.salvar(lida)
        await s.commit()

    async with sessoes() as s:
        relida = await s.repo.buscar_por_id(original.id)
    assert agregado.estado(relida) == agregado.estado(lida)
    assert relida.versao == 2


@IMPLEMENTACOES
@AGREGADOS
async def test_escrita_concorrente_obsoleta_e_recusada(sessoes, agregado):
    original = agregado.criar()
    await _gravar(sessoes, original)

    async with sessoes() as s1, sessoes() as s2:
        a = await s1.repo.buscar_por_id(original.id)
        b = await s2.repo.buscar_por_id(original.id)
        agregado.alterar(a)
        await s1.repo.salvar(a)
        await s1.commit()
        agregado.alterar_concorrente(b)
        with pytest.raises(ConflitoError) as erro:
            await s2.repo.salvar(b)

    assert erro.value.chave == "generic.versao_desatualizada"
    async with sessoes() as s:
        assert agregado.estado(await s.repo.buscar_por_id(original.id)) == agregado.estado(a)
