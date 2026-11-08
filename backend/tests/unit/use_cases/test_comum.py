"""Busca por id com 404 padronizado, compartilhada pelos casos de uso."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from application.use_cases._comum import carregar_ocorrencia, carregar_viatura, obter_ou_falhar
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.viatura.entity import Viatura
from tests.fakes.repositorio_ocorrencia_fake import RepositorioOcorrenciaFake
from tests.fakes.repositorio_viatura_fake import RepositorioViaturaFake

AGORA = datetime(2026, 11, 8, 12, 0, tzinfo=UTC)


async def test_obter_ou_falhar_devolve_o_que_a_busca_encontrou() -> None:
    alvo = uuid4()

    async def buscar(entidade_id: UUID) -> str | None:
        return "achou" if entidade_id == alvo else None

    assert await obter_ou_falhar(buscar, alvo, "Não achou.", chave="teste.not_found") == "achou"


async def test_obter_ou_falhar_lanca_404_com_a_chave_informada() -> None:
    async def buscar(_: UUID) -> str | None:
        return None

    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await obter_ou_falhar(buscar, uuid4(), "Não achou.", chave="teste.not_found")
    assert erro.value.chave == "teste.not_found"
    assert str(erro.value) == "Não achou."


async def test_carregar_ocorrencia_inexistente_usa_a_chave_da_ocorrencia() -> None:
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await carregar_ocorrencia(RepositorioOcorrenciaFake(), uuid4())
    assert erro.value.chave == "ocorrencia.not_found"


async def test_carregar_viatura_existente_e_inexistente() -> None:
    repo = RepositorioViaturaFake()
    viatura = Viatura(prefixo="VTR-01", placa="ABC1D23", atualizada_em=AGORA)
    await repo.salvar(viatura)

    assert (await carregar_viatura(repo, viatura.id)).prefixo == "VTR-01"
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await carregar_viatura(repo, uuid4())
    assert erro.value.chave == "viatura.not_found"


async def test_obter_ou_falhar_repassa_os_detalhes_do_erro() -> None:
    async def buscar(_: UUID) -> str | None:
        return None

    alvo = uuid4()
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await obter_ou_falhar(buscar, alvo, "Não achou.", chave="teste.not_found", medida_id=str(alvo))
    assert erro.value.detalhes == {"medida_id": str(alvo)}
