"""obter_ou_falhar: busca por id que devolve a entidade ou lança EntidadeNaoEncontradaError (404)."""
from uuid import UUID, uuid4

import pytest

from application.use_cases._comum import obter_ou_falhar
from domain.shared.exceptions import EntidadeNaoEncontradaError


class _Busca:
    def __init__(self, resultado: object | None) -> None:
        self.resultado = resultado
        self.ids: list[UUID] = []

    async def __call__(self, entidade_id: UUID) -> object | None:
        self.ids.append(entidade_id)
        return self.resultado


async def test_devolve_a_entidade_encontrada_pelo_id() -> None:
    entidade, entidade_id = object(), uuid4()
    busca = _Busca(entidade)

    assert await obter_ou_falhar(busca, entidade_id, "Não encontrada.", chave="x.nao_encontrada") is entidade
    assert busca.ids == [entidade_id]


async def test_ausente_lanca_erro_com_mensagem_chave_e_detalhes() -> None:
    entidade_id = uuid4()

    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await obter_ou_falhar(_Busca(None), entidade_id, "Laudo não encontrado.", chave="laudo.nao_encontrado", laudo_id=str(entidade_id))

    assert str(erro.value) == "Laudo não encontrado."
    assert erro.value.chave == "laudo.nao_encontrado"
    assert erro.value.detalhes == {"laudo_id": str(entidade_id)}


async def test_sem_detalhes_o_erro_nao_carrega_extras() -> None:
    with pytest.raises(EntidadeNaoEncontradaError) as erro:
        await obter_ou_falhar(_Busca(None), uuid4(), "Ocorrência não encontrada.", chave="ocorrencia.not_found")

    assert erro.value.detalhes == {}
