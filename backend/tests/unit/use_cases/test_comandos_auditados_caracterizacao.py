"""Caracterização dos comandos sobre agregados existentes antes do Template Method (`ComandoAuditado`).

Fixa o registro de auditoria completo, o commit único, a saída e o que acontece quando a regra recusa.
"""
import hashlib
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from application.ports.inbound.interface_gerir_inqueritos import ConcluirInqueritoInput
from application.ports.inbound.interface_gerir_laudos import AnexarLaudoInput
from application.ports.inbound.interface_gerir_medidas_protetivas import RenovarMedidaInput, RevogarMedidaInput
from application.use_cases.inquerito.consultar_inqueritos import ConcluirInquerito
from application.use_cases.laudo.anexar_laudo import AnexarLaudo
from application.use_cases.medida_protetiva.renovar_medida import RenovarMedida
from application.use_cases.medida_protetiva.revogar_medida import RevogarMedida
from domain.inquerito.entity import Inquerito
from domain.laudo.entity import LaudoPericial, TipoPericia
from domain.medida_protetiva.entity import MedidaProtetiva
from domain.shared.exceptions import AcessoNegadoError, ConflitoError, EntidadeNaoEncontradaError
from tests.fakes.atores import AGENTE, DELEGADO
from tests.fakes.portas_fake import AuditoriaFake, RelogioFake, UnidadeDeTrabalhoFake
from tests.fakes.repositorio_laudo_inquerito_fake import (
    ArmazenamentoArquivosFake,
    RepositorioInqueritoFake,
    RepositorioLaudoFake,
)
from tests.fakes.repositorio_medida_fake import RepositorioMedidaProtetivaFake

CONCEDIDA_EM = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)
AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)
PDF = b"%PDF-1.7 laudo"


@pytest.fixture
def relogio() -> RelogioFake:
    return RelogioFake(AGORA)


@pytest.fixture
def uow() -> UnidadeDeTrabalhoFake:
    return UnidadeDeTrabalhoFake()


@pytest.fixture
def auditoria() -> AuditoriaFake:
    return AuditoriaFake()


async def _medida(repo: RepositorioMedidaProtetivaFake) -> MedidaProtetiva:
    medida = MedidaProtetiva.conceder(
        numero_referencia="MP-2026-000001", ocorrencia_id=uuid4(), delegado_id=DELEGADO.id,
        vitima_id=uuid4(), agressor_id=uuid4(), tipos_restricao=["AFASTAMENTO_DO_LAR"],
        data_inicio=date(2026, 11, 1), prazo_dias=30, instante=CONCEDIDA_EM,
    )
    await repo.salvar(medida)
    return medida


async def test_renovar_audita_vencimento_e_prazo_antes_e_depois(relogio, uow, auditoria) -> None:
    repo = RepositorioMedidaProtetivaFake()
    medida = await _medida(repo)

    saida = await RenovarMedida(repo, relogio, uow, auditoria).executar(
        DELEGADO, RenovarMedidaInput(medida.id, dias_adicionais=15, justificativa="Persistência do risco à vítima.")
    )

    [registro] = auditoria.registros
    assert (registro.operacao, registro.entidade, registro.entidade_id) == (
        "medida_protetiva.renovar", "medida_protetiva", str(medida.id)
    )
    assert (registro.quem, registro.quando) == (DELEGADO.id, AGORA)
    assert registro.dados_antes == {"data_vencimento": "2026-12-01", "prazo_dias": 30}
    assert registro.dados_depois == {
        "data_vencimento": "2026-12-16", "prazo_dias": 45, "dias_adicionais": 15,
        "justificativa": "Persistência do risco à vítima.",
    }
    assert uow.commits == 1
    assert (saida.prazo_dias, saida.data_vencimento) == (45, "2026-12-16")
    assert (await repo.buscar_por_id(medida.id)).prazo_dias == 45


async def test_revogar_audita_status_e_motivo(relogio, uow, auditoria) -> None:
    repo = RepositorioMedidaProtetivaFake()
    medida = await _medida(repo)

    saida = await RevogarMedida(repo, relogio, uow, auditoria).executar(
        DELEGADO, RevogarMedidaInput(medida.id, motivo="Cessação do risco atestada pela equipe.")
    )

    [registro] = auditoria.registros
    assert (registro.operacao, registro.entidade_id) == ("medida_protetiva.revogar", str(medida.id))
    assert registro.dados_antes == {"status": "ATIVA"}
    assert registro.dados_depois == {"status": "REVOGADA", "motivo_revogacao": "Cessação do risco atestada pela equipe."}
    assert uow.commits == 1 and saida.status == "REVOGADA"


async def test_revogar_duas_vezes_e_recusado_sem_auditar_nem_confirmar(relogio, uow, auditoria) -> None:
    repo = RepositorioMedidaProtetivaFake()
    medida = await _medida(repo)
    uc = RevogarMedida(repo, relogio, uow, auditoria)
    await uc.executar(DELEGADO, RevogarMedidaInput(medida.id, motivo="Cessação do risco atestada pela equipe."))

    with pytest.raises(ConflitoError):
        await uc.executar(DELEGADO, RevogarMedidaInput(medida.id, motivo="Segunda revogação indevida do mesmo ato."))

    assert len(auditoria.registros) == 1 and uow.commits == 1


async def test_medida_exige_delegado_e_existencia(relogio, uow, auditoria) -> None:
    repo = RepositorioMedidaProtetivaFake()
    medida = await _medida(repo)
    with pytest.raises(AcessoNegadoError):
        await RenovarMedida(repo, relogio, uow, auditoria).executar(
            AGENTE, RenovarMedidaInput(medida.id, dias_adicionais=15, justificativa="Persistência do risco à vítima.")
        )
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await RevogarMedida(repo, relogio, uow, auditoria).executar(
            DELEGADO, RevogarMedidaInput(uuid4(), motivo="Cessação do risco atestada pela equipe.")
        )
    assert erro.value.chave == "medida.nao_encontrada"
    assert auditoria.registros == [] and uow.commits == 0


async def test_concluir_inquerito_audita_numero_e_status(relogio, uow, auditoria) -> None:
    inqueritos = RepositorioInqueritoFake()
    inquerito = Inquerito.instaurar(
        numero="IP-2026-000001", ementa="Série de furtos no centro da cidade", delegado_id=DELEGADO.id, instante=CONCEDIDA_EM
    )
    await inqueritos.salvar(inquerito)
    from tests.fakes.repositorio_ocorrencia_fake import RepositorioOcorrenciaFake

    saida = await ConcluirInquerito(inqueritos, RepositorioOcorrenciaFake(), relogio, uow, auditoria).executar(
        DELEGADO, ConcluirInqueritoInput(inquerito.id, "Relatório final com indiciamento dos autores identificados.")
    )

    [registro] = auditoria.registros
    assert (registro.operacao, registro.entidade, registro.entidade_id) == (
        "inquerito.concluir", "inquerito", str(inquerito.id)
    )
    assert registro.dados_antes is None
    assert registro.dados_depois == {"numero": "IP-2026-000001", "status": "CONCLUIDO"}
    assert uow.commits == 1 and saida.status == "CONCLUIDO" and saida.concluido_em == AGORA.isoformat()


async def _laudo_em_analise(repo: RepositorioLaudoFake) -> LaudoPericial:
    laudo = LaudoPericial.solicitar(
        numero_referencia="LP-2026-000001", tipo_pericia=TipoPericia.VEICULAR,
        descricao_solicitacao="Perícia metalográfica de adulteração de chassi de veículo",
        solicitante_id=DELEGADO.id, instante=CONCEDIDA_EM, ocorrencia_id=uuid4(),
    )
    await repo.salvar(laudo)
    return laudo


async def test_anexar_laudo_guarda_arquivo_e_audita_hash(relogio, uow, auditoria) -> None:
    repo, armazenamento = RepositorioLaudoFake(), ArmazenamentoArquivosFake()
    laudo = await _laudo_em_analise(repo)

    saida = await AnexarLaudo(repo, armazenamento, relogio, uow, auditoria).executar(
        DELEGADO, AnexarLaudoInput(laudo.id, "Constatou-se remarcação química e lixamento do chassi original", PDF, "laudo.pdf")
    )

    hash_pdf = hashlib.sha256(PDF).hexdigest()
    [registro] = auditoria.registros
    assert (registro.operacao, registro.entidade, registro.entidade_id) == ("laudo.anexar", "laudo_pericial", str(laudo.id))
    assert registro.dados_antes is None
    assert registro.dados_depois == {
        "numero_referencia": "LP-2026-000001", "arquivo_nome": "laudo.pdf", "hash_sha256": hash_pdf, "status": "CONCLUIDO",
    }
    assert uow.commits == 1
    assert (saida.status, saida.hash_sha256, saida.perito_id) == ("CONCLUIDO", hash_pdf, DELEGADO.id)
    assert list(armazenamento.arquivos.values()) == [PDF]


async def test_anexar_laudo_recusa_formato_sem_gravar_nada(relogio, uow, auditoria) -> None:
    repo, armazenamento = RepositorioLaudoFake(), ArmazenamentoArquivosFake()
    laudo = await _laudo_em_analise(repo)

    with pytest.raises(Exception) as erro:
        await AnexarLaudo(repo, armazenamento, relogio, uow, auditoria).executar(
            DELEGADO, AnexarLaudoInput(laudo.id, "Constatou-se remarcação química e lixamento do chassi original", PDF, "laudo.docx")
        )

    assert erro.value.chave == "laudo.formato_invalido"
    assert armazenamento.arquivos == {} and auditoria.registros == [] and uow.commits == 0
