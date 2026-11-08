"""Template Method dos comandos auditados: a ordem dos passos e o que acontece quando um passo falha."""
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from application.ports.inbound.ator import Ator
from application.use_cases._base import ComandoAuditado
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import ConflitoError
from tests.fakes.atores import DELEGADO
from tests.fakes.portas_fake import AuditoriaFake, PublicadorEventosFake, RelogioFake, UnidadeDeTrabalhoFake

AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)


@dataclass
class Contador:
    valor: int = 0
    id: UUID = field(default_factory=uuid4)


class Incrementar(ComandoAuditado[Contador, int, int]):
    """Comando de brinquedo: registra cada passo em `passos` para conferir a ordem."""

    operacao = OperacaoAuditada.MEDIDA_PROTETIVA_RENOVAR
    entidade_auditada = EntidadeAuditada.MEDIDA_PROTETIVA

    def __init__(self, contador: Contador, *, recusar: bool = False, **portas: Any) -> None:
        super().__init__(**portas)
        self.contador, self.recusar, self.passos, self.salvo = contador, recusar, [], None

    def _autorizar(self, ator: Ator) -> None:
        self.passos.append("autorizar")

    async def _carregar(self, ator: Ator, entidade_id: UUID) -> Contador:
        self.passos.append("carregar")
        return self.contador

    def _estado_antes(self, entidade: Contador) -> dict[str, object]:
        return {"valor": entidade.valor}

    async def _aplicar(self, entidade: Contador, ator: Ator, entrada: int, agora: datetime) -> None:
        self.passos.append("aplicar")
        if self.recusar:
            raise ConflitoError("Recusado.", chave="teste.recusado")
        entidade.valor += entrada

    async def _salvar(self, entidade: Contador) -> None:
        self.passos.append("salvar")
        self.salvo = entidade.valor

    def _estado_depois(self, entidade: Contador, entrada: int) -> dict[str, object]:
        return {"valor": entidade.valor, "incremento": entrada}

    async def _efeitos_na_transacao(self, entidade: Contador, ator: Ator, agora: datetime) -> list[EventoDominio]:
        self.passos.append("efeitos")
        return [EventoDominio(tipo="EFEITO", ocorrido_em=agora, dados={})]

    def _eventos(self, entidade: Contador, agora: datetime) -> list[EventoDominio]:
        return [EventoDominio(tipo="INCREMENTADO", ocorrido_em=agora, dados={"valor": entidade.valor})]

    async def _saida(self, entidade: Contador, ator: Ator, agora: datetime) -> int:
        self.passos.append("saida")
        return entidade.valor

    async def executar(self, ator: Ator, incremento: int) -> int:
        return await self._executar_comando(ator, self.contador.id, incremento)


@pytest.fixture
def portas() -> dict[str, Any]:
    return {
        "uow": UnidadeDeTrabalhoFake(),
        "relogio": RelogioFake(AGORA),
        "auditoria": AuditoriaFake(),
        "publicador": PublicadorEventosFake(),
    }


async def test_executa_os_passos_na_ordem_e_audita_antes_e_depois(portas) -> None:
    contador = Contador(valor=2)
    uc = Incrementar(contador, **portas)

    assert await uc.executar(DELEGADO, 3) == 5

    assert uc.passos == ["autorizar", "carregar", "aplicar", "salvar", "efeitos", "saida"]
    [registro] = portas["auditoria"].registros
    assert (registro.quem, registro.quando, registro.entidade_id) == (DELEGADO.id, AGORA, str(contador.id))
    assert (registro.operacao, registro.entidade) == ("medida_protetiva.renovar", "medida_protetiva")
    assert (registro.dados_antes, registro.dados_depois) == ({"valor": 2}, {"valor": 5, "incremento": 3})
    assert portas["uow"].commits == 1


async def test_eventos_do_comando_saem_antes_dos_efeitos_e_so_depois_do_commit(portas) -> None:
    await Incrementar(Contador(), **portas).executar(DELEGADO, 1)

    assert portas["publicador"].tipos() == ["INCREMENTADO", "EFEITO"]


async def test_recusa_no_aplicar_desfaz_sem_salvar_auditar_nem_publicar(portas) -> None:
    uc = Incrementar(Contador(), recusar=True, **portas)

    with pytest.raises(ConflitoError):
        await uc.executar(DELEGADO, 1)

    assert uc.salvo is None
    assert portas["auditoria"].registros == [] and portas["publicador"].eventos == []
    assert (portas["uow"].commits, portas["uow"].rollbacks) == (0, 1)


async def test_sem_publicador_o_comando_nao_publica(portas) -> None:
    portas.pop("publicador")

    assert await Incrementar(Contador(), **portas).executar(DELEGADO, 4) == 4
