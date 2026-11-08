"""Alerta de criticidade (UC11): DTOs, transação obrigatória, metadados do alerta e chaves dos erros."""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_inteligencia_areas_risco import AlertaCriticidadeInput
from application.use_cases.inteligencia.alertas_criticidade import ConfirmarCienciaAlerta, EmitirAlertaCriticidade
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.usuario.entity import Papel
from tests.fakes.portas_fake import AuditoriaFake, PublicadorEventosFake, RelogioFake, UnidadeDeTrabalhoFake
from tests.fakes.repositorio_notificacao_fake import RepositorioNotificacaoFake

AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)
SUPERVISOR = Ator(id=uuid4(), papel=Papel.SUPERVISOR, login="supervisor", ip="10.0.0.9")
ALERTA = AlertaCriticidadeInput(
    titulo="Zona Crítica Centro",
    mensagem="Reiteração de roubos no perímetro central.",
    area_risco_id="area-risco-1",
    latitude=-29.7845,
    longitude=-55.7912,
    raio_metros=600.0,
    nivel_criticidade="CRITICA",
    papel_destinatario="OPERADOR_CENTRAL",
)


@pytest.fixture
def portas() -> dict:
    return {
        "notificacoes": RepositorioNotificacaoFake(),
        "auditoria": AuditoriaFake(),
        "publicador": PublicadorEventosFake(),
        "relogio": RelogioFake(AGORA),
        "uow": UnidadeDeTrabalhoFake(),
    }


def _emitir(p: dict) -> EmitirAlertaCriticidade:
    return EmitirAlertaCriticidade(p["notificacoes"], p["auditoria"], p["publicador"], p["relogio"], p["uow"])


def _confirmar(p: dict) -> ConfirmarCienciaAlerta:
    return ConfirmarCienciaAlerta(p["notificacoes"], p["auditoria"], p["relogio"], p["uow"])


async def test_emitir_grava_notificacao_audita_publica_e_devolve_dto(portas) -> None:
    saida = await _emitir(portas).executar(SUPERVISOR, ALERTA)

    [notificacao] = portas["notificacoes"].itens
    assert (notificacao.papel_destinatario, notificacao.prioridade.value, notificacao.link) == ("OPERADOR_CENTRAL", "CRITICA", "/painel")
    assert notificacao.metadados["area_risco_id"] == "area-risco-1"
    [registro] = portas["auditoria"].registros
    assert (registro.operacao, registro.entidade_id, registro.ip) == ("inteligencia.emitir_alerta", str(notificacao.id), "10.0.0.9")
    assert registro.dados_depois["nivel_criticidade"] == "CRITICA"
    assert portas["publicador"].tipos() == ["ALERTA_CRITICIDADE"]
    assert portas["uow"].commits == 1
    assert (saida.alerta_id, saida.titulo, saida.status, saida.criada_em) == (
        str(notificacao.id), "Zona Crítica Centro", "EMITIDO", AGORA.isoformat()
    )


async def test_nivel_alto_gera_notificacao_de_prioridade_alta(portas) -> None:
    await _emitir(portas).executar(SUPERVISOR, AlertaCriticidadeInput(**{**ALERTA.__dict__, "nivel_criticidade": "ALTA"}))

    assert portas["notificacoes"].itens[0].prioridade.value == "ALTA"


async def test_ciencia_marca_lida_e_audita(portas) -> None:
    saida = await _emitir(portas).executar(SUPERVISOR, ALERTA)

    await _confirmar(portas).executar(SUPERVISOR, saida.alerta_id)

    registro = portas["auditoria"].registros[-1]
    assert (registro.operacao, registro.dados_depois) == (
        "inteligencia.registrar_ciencia", {"supervisor": "supervisor", "papel": "SUPERVISOR"}
    )
    assert registro.ip == "10.0.0.9"
    assert portas["uow"].commits == 2


@pytest.mark.parametrize("alerta_id", ["nao-e-uuid", str(uuid4())])
async def test_ciencia_de_alerta_invalido_ou_inexistente_responde_404_com_chave(portas, alerta_id: str) -> None:
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await _confirmar(portas).executar(SUPERVISOR, alerta_id)

    assert erro.value.chave == "inteligencia.alerta_nao_encontrado"
    assert portas["auditoria"].registros == [] and portas["uow"].commits == 0
