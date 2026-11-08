"""Caracterização de instaurar inquérito e solicitar laudo (antes sem teste unitário) antes da decomposição."""
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from application.ports.inbound.interface_gerir_inqueritos import InstaurarInqueritoInput
from application.ports.inbound.interface_gerir_laudos import SolicitarLaudoInput
from application.use_cases.inquerito.instaurar_inquerito import InstaurarInquerito
from application.use_cases.laudo.solicitar_laudo import SolicitarLaudo
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.exceptions import AcessoNegadoError, EntidadeNaoEncontradaError, ValorInvalidoError
from domain.shared.geo import Coordenada
from tests.fakes.atores import AGENTE, DELEGADO
from tests.fakes.portas_fake import AuditoriaFake, GeradorNumeroSequencialFake, RelogioFake, UnidadeDeTrabalhoFake
from tests.fakes.repositorio_laudo_inquerito_fake import RepositorioInqueritoFake, RepositorioLaudoFake
from tests.fakes.repositorio_ocorrencia_fake import RepositorioOcorrenciaFake

AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)
EMENTA = "Série de furtos no centro da cidade"


async def _validada(repo: RepositorioOcorrenciaFake) -> Ocorrencia:
    oc = Ocorrencia.registrar(
        agente_policial_id=AGENTE.id, natureza="Furto", descricao="Furto de bicicleta em frente à escola municipal.",
        localizacao="Centro", coordenada=Coordenada(-29.78, -55.79), data_hora_fato=AGORA - timedelta(hours=3),
        numero_protocolo=f"SGOPI-2026-{uuid4().int % 999999:06d}", agora=AGORA - timedelta(hours=2),
        envolvidos=[Envolvido(nome="Maria", tipo=TipoEnvolvido.VITIMA)],
    )
    oc.validar(DELEGADO.id, AGORA - timedelta(hours=1), "Validada")
    await repo.salvar(oc)
    return oc


@pytest.fixture
def portas() -> dict:
    return {
        "ocorrencias": RepositorioOcorrenciaFake(), "inqueritos": RepositorioInqueritoFake(), "laudos": RepositorioLaudoFake(),
        "gerador": GeradorNumeroSequencialFake(), "relogio": RelogioFake(AGORA), "uow": UnidadeDeTrabalhoFake(),
        "auditoria": AuditoriaFake(),
    }


def _instaurar(p: dict) -> InstaurarInquerito:
    return InstaurarInquerito(p["inqueritos"], p["ocorrencias"], p["gerador"], p["relogio"], p["uow"], p["auditoria"])


def _solicitar(p: dict) -> SolicitarLaudo:
    return SolicitarLaudo(p["laudos"], p["ocorrencias"], p["inqueritos"], p["gerador"], p["relogio"], p["uow"], p["auditoria"])


async def test_instaurar_vincula_ocorrencias_audita_e_devolve_resumos(portas) -> None:
    oc = await _validada(portas["ocorrencias"])

    saida = await _instaurar(portas).executar(DELEGADO, InstaurarInqueritoInput(EMENTA, [oc.id]))

    assert (saida.numero, saida.status, [r.id for r in saida.ocorrencias]) == ("IP-2026-000001", "EM_ANDAMENTO", [oc.id])
    [registro] = portas["auditoria"].registros
    assert (registro.operacao, registro.entidade, registro.entidade_id) == ("inquerito.instaurar", "inquerito", str(saida.id))
    assert registro.dados_depois == {"numero": "IP-2026-000001", "ementa": EMENTA, "ocorrencias_vinculadas": [str(oc.id)]}
    assert portas["uow"].commits == 1
    assert (await portas["ocorrencias"].buscar_por_id(oc.id)).inquerito_id == saida.id


async def test_instaurar_recusa_ocorrencia_inexistente_sem_gravar(portas) -> None:
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await _instaurar(portas).executar(DELEGADO, InstaurarInqueritoInput(EMENTA, [uuid4()]))

    assert erro.value.chave == "ocorrencia.nao_encontrada"
    assert portas["auditoria"].registros == [] and portas["uow"].commits == 0


async def test_instaurar_exige_delegado(portas) -> None:
    with pytest.raises(AcessoNegadoError):
        await _instaurar(portas).executar(AGENTE, InstaurarInqueritoInput(EMENTA))


async def test_solicitar_laudo_audita_vinculos_e_devolve_numero(portas) -> None:
    oc = await _validada(portas["ocorrencias"])

    saida = await _solicitar(portas).executar(
        DELEGADO, SolicitarLaudoInput("BALISTICA", "Exame de confronto balístico nos projéteis", ocorrencia_id=oc.id)
    )

    assert (saida.numero_referencia, saida.status, saida.ocorrencia_id) == ("LP-2026-000001", "SOLICITADO", oc.id)
    [registro] = portas["auditoria"].registros
    assert (registro.operacao, registro.entidade) == ("laudo.solicitar", "laudo_pericial")
    assert registro.dados_depois == {
        "numero_referencia": "LP-2026-000001", "tipo_pericia": "BALISTICA", "ocorrencia_id": str(oc.id), "inquerito_id": None,
    }
    assert portas["uow"].commits == 1


@pytest.mark.parametrize(
    ("entrada", "erro", "chave"),
    [
        (SolicitarLaudoInput("BALISTICA", "Exame de confronto balístico", ocorrencia_id=uuid4()), EntidadeNaoEncontradaError, "ocorrencia.nao_encontrada"),
        (SolicitarLaudoInput("BALISTICA", "Exame de confronto balístico", inquerito_id=uuid4()), EntidadeNaoEncontradaError, "inquerito.nao_encontrado"),
        (SolicitarLaudoInput("ASTROLOGICA", "Exame de confronto balístico", ocorrencia_id=None), ValorInvalidoError, "laudo.tipo_invalido"),
    ],
)
async def test_solicitar_recusa_vinculo_inexistente_e_tipo_invalido(portas, entrada, erro, chave) -> None:
    with pytest.raises(erro) as exc:
        await _solicitar(portas).executar(DELEGADO, entrada)

    assert exc.value.chave == chave
    assert portas["auditoria"].registros == [] and portas["uow"].commits == 0
