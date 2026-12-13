"""AnexarLaudo não deixa PDF órfão no armazenamento (N-04 / E-05).

O arquivo só é gravado depois de a regra de domínio aceitar o anexo e é removido
(compensação do ``ComandoAuditado``) se a transação falhar depois da gravação.
"""
from datetime import UTC, datetime
from uuid import uuid4

import pytest

from application.ports.inbound.interface_gerir_laudos import AnexarLaudoInput
from application.use_cases.laudo.anexar_laudo import AnexarLaudo
from domain.laudo.entity import LaudoPericial, TipoPericia
from domain.shared.exceptions import ConflitoError, ValorInvalidoError
from tests.fakes.atores import DELEGADO
from tests.fakes.portas_fake import AuditoriaFake, RelogioFake, UnidadeDeTrabalhoFake
from tests.fakes.repositorio_laudo_inquerito_fake import ArmazenamentoArquivosFake, RepositorioLaudoFake

AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)
PDF = b"%PDF-1.7 laudo"
CONCLUSOES = "Constatou-se remarcação química e lixamento do chassi original"


async def _laudo(repo: RepositorioLaudoFake) -> LaudoPericial:
    laudo = LaudoPericial.solicitar(
        numero_referencia="LP-2026-000001", tipo_pericia=TipoPericia.VEICULAR,
        descricao_solicitacao="Perícia metalográfica de adulteração de chassi de veículo",
        solicitante_id=DELEGADO.id, instante=AGORA, ocorrencia_id=uuid4(),
    )
    await repo.salvar(laudo)
    return laudo


def _anexar(repo, armazenamento, uow=None) -> AnexarLaudo:
    return AnexarLaudo(repo, armazenamento, RelogioFake(AGORA), uow or UnidadeDeTrabalhoFake(), AuditoriaFake())


async def test_laudo_ja_concluido_e_recusado_sem_gravar_novo_arquivo() -> None:
    repo, armazenamento = RepositorioLaudoFake(), ArmazenamentoArquivosFake()
    laudo = await _laudo(repo)
    await _anexar(repo, armazenamento).executar(DELEGADO, AnexarLaudoInput(laudo.id, CONCLUSOES, PDF, "laudo.pdf"))

    with pytest.raises(ConflitoError) as erro:
        await _anexar(repo, armazenamento).executar(DELEGADO, AnexarLaudoInput(laudo.id, CONCLUSOES, b"%PDF outro", "outro.pdf"))

    assert erro.value.chave == "laudo.ja_concluido"
    assert list(armazenamento.arquivos.values()) == [PDF]


async def test_conclusoes_curtas_sao_recusadas_sem_gravar_arquivo() -> None:
    repo, armazenamento = RepositorioLaudoFake(), ArmazenamentoArquivosFake()
    laudo = await _laudo(repo)

    with pytest.raises(ValorInvalidoError) as erro:
        await _anexar(repo, armazenamento).executar(DELEGADO, AnexarLaudoInput(laudo.id, "curta", PDF, "laudo.pdf"))

    assert erro.value.chave == "laudo.conclusoes_curtas"
    assert armazenamento.arquivos == {}


async def test_falha_no_commit_remove_o_arquivo_gravado() -> None:
    repo, armazenamento = RepositorioLaudoFake(), ArmazenamentoArquivosFake()
    laudo = await _laudo(repo)
    uow = UnidadeDeTrabalhoFake(falhar_commit=True)

    with pytest.raises(RuntimeError):
        await _anexar(repo, armazenamento, uow).executar(DELEGADO, AnexarLaudoInput(laudo.id, CONCLUSOES, PDF, "laudo.pdf"))

    assert armazenamento.arquivos == {} and armazenamento.removidos == ["arquivo-1"]
