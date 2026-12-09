"""ComandoAuditado: ordem fixa autorizar → carregar → aplicar → salvar → auditar → efeitos → commit → publicar → saída."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar
from uuid import UUID, uuid4

import pytest

from application.ports.inbound.ator import Ator
from application.use_cases._base import ComandoAuditado, ComandoCriacaoAuditado
from domain.auditoria.evento import EventoAuditoria
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import AcessoNegadoError, ConflitoError
from tests.fakes.atores import DELEGADO
from tests.fakes.portas_fake import AuditoriaFake, PublicadorEventosFake, RelogioFake, UnidadeDeTrabalhoFake


@dataclass
class _Entidade:
    id: UUID = field(default_factory=uuid4)
    valor: str = ""


@dataclass(frozen=True)
class _Alterada(EventoAuditoria):
    ENTIDADE: ClassVar[str] = "TESTE"

    entidade_id: UUID
    valor: str

    def id_entidade(self) -> str:
        return str(self.entidade_id)

    def dados_depois(self) -> dict[str, Any]:
        return {"valor": self.valor}


# Atribuída depois da classe para não registrar o evento de teste no catálogo de auditoria.
_Alterada.OPERACAO = "teste.alterar"


@dataclass(frozen=True)
class _Dados:
    entidade_id: UUID
    valor: str


class _Comando(ComandoAuditado[_Entidade, _Dados, str]):
    """Registra cada passo em ``passos`` e falha no passo pedido em ``falhar_em``."""

    def __init__(self, entidade: _Entidade, falhar_em: str | None = None, eventos: tuple[EventoDominio, ...] = (), **portas: Any) -> None:
        super().__init__(**portas)
        self.entidade, self.falhar_em, self.eventos = entidade, falhar_em, eventos
        self.passos: list[str] = []

    def _passo(self, nome: str) -> None:
        self.passos.append(nome)
        if self.falhar_em == nome:
            raise ConflitoError(f"falha em {nome}", chave="teste.falha")

    def _autorizar(self, ator: Ator) -> None:
        self._passo("autorizar")

    async def _carregar(self, ator: Ator, dados: _Dados) -> _Entidade:
        self._passo("carregar")
        return self.entidade

    async def _aplicar(self, entidade: _Entidade, ator: Ator, dados: _Dados, agora: datetime) -> EventoAuditoria:
        self._passo("aplicar")
        entidade.valor = dados.valor
        return _Alterada(entidade.id, entidade.valor)

    async def _salvar(self, entidade: _Entidade) -> None:
        self._passo("salvar")

    async def _efeitos_na_transacao(self, entidade: _Entidade, agora: datetime) -> tuple[EventoDominio, ...]:
        self._passo("efeitos")
        return self.eventos

    async def _saida(self, entidade: _Entidade, ator: Ator, agora: datetime) -> str:
        self._passo("saida")
        return entidade.valor


@pytest.fixture
def portas() -> dict[str, Any]:
    return {"uow": UnidadeDeTrabalhoFake(), "relogio": RelogioFake(), "auditoria": AuditoriaFake(), "publicador": PublicadorEventosFake()}


def _evento() -> EventoDominio:
    return EventoDominio(tipo="teste.alterado", ocorrido_em=RelogioFake().agora(), dados={"id": str(uuid4())})


async def test_executa_os_passos_na_ordem_e_devolve_a_saida(portas) -> None:
    entidade = _Entidade()
    comando = _Comando(entidade, **portas)

    saida = await comando.executar(DELEGADO, _Dados(entidade.id, "novo"))

    assert saida == "novo"
    assert comando.passos == ["autorizar", "carregar", "aplicar", "salvar", "efeitos", "saida"]
    assert portas["uow"].commits == 1


async def test_audita_o_evento_devolvido_por_aplicar_com_o_contexto_do_ator(portas) -> None:
    entidade = _Entidade()

    await _Comando(entidade, **portas).executar(DELEGADO, _Dados(entidade.id, "novo"))

    assert portas["auditoria"].eventos == [_Alterada(entidade.id, "novo")]
    registro = portas["auditoria"].registros[0]
    assert (registro.quem, registro.quando, registro.operacao) == (DELEGADO.id, portas["relogio"].agora(), "teste.alterar")


async def test_publica_os_eventos_dos_efeitos_so_depois_do_commit(portas) -> None:
    eventos = (_evento(), _evento())

    await _Comando(_Entidade(), eventos=eventos, **portas).executar(DELEGADO, _Dados(uuid4(), "x"))

    assert portas["publicador"].eventos == list(eventos)


async def test_sem_autorizacao_nada_e_carregado_nem_gravado(portas) -> None:
    comando = _Comando(_Entidade(), **portas)
    comando._autorizar = lambda ator: (_ for _ in ()).throw(AcessoNegadoError("negado", chave="teste.negado"))

    with pytest.raises(AcessoNegadoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert comando.passos == []
    assert (portas["uow"].commits, portas["auditoria"].eventos) == (0, [])


@pytest.mark.parametrize("passo", ["carregar", "aplicar", "salvar", "efeitos"])
async def test_falha_na_transacao_desfaz_sem_commit_nem_publicacao(portas, passo) -> None:
    comando = _Comando(_Entidade(), falhar_em=passo, eventos=(_evento(),), **portas)

    with pytest.raises(ConflitoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert (portas["uow"].commits, portas["uow"].rollbacks) == (0, 1)
    assert portas["publicador"].eventos == []
    assert "saida" not in comando.passos


async def test_eventos_sem_publicador_configurado_e_erro_de_montagem(portas) -> None:
    del portas["publicador"]

    with pytest.raises(RuntimeError):
        await _Comando(_Entidade(), eventos=(_evento(),), **portas).executar(DELEGADO, _Dados(uuid4(), "x"))


# ------------------------------------------------ compensação de efeitos externos (N-04)
class _ComandoComCompensacao(_Comando):
    """Registra a compensação; com ``compensacao_falha`` a própria compensação lança."""

    def __init__(self, *args: Any, compensacao_falha: bool = False, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.compensacao_falha = compensacao_falha

    async def _compensar(self, entidade: _Entidade) -> None:
        self.passos.append("compensar")
        if self.compensacao_falha:
            raise OSError("disco indisponível")


@pytest.mark.parametrize("passo", ["salvar", "efeitos"])
async def test_falha_depois_de_aplicar_compensa_os_efeitos_externos(portas, passo) -> None:
    comando = _ComandoComCompensacao(_Entidade(), falhar_em=passo, **portas)

    with pytest.raises(ConflitoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert comando.passos[-1] == "compensar"


async def test_falha_no_commit_compensa_os_efeitos_externos(portas) -> None:
    portas["uow"] = UnidadeDeTrabalhoFake(falhar_commit=True)
    comando = _ComandoComCompensacao(_Entidade(), **portas)

    with pytest.raises(RuntimeError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert comando.passos == ["autorizar", "carregar", "aplicar", "salvar", "efeitos", "compensar"]


@pytest.mark.parametrize("passo", ["carregar", "aplicar"])
async def test_falha_antes_de_aplicar_concluir_nao_compensa(portas, passo) -> None:
    comando = _ComandoComCompensacao(_Entidade(), falhar_em=passo, **portas)

    with pytest.raises(ConflitoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert "compensar" not in comando.passos


async def test_falha_da_compensacao_nao_esconde_o_erro_original(portas) -> None:
    comando = _ComandoComCompensacao(_Entidade(), falhar_em="salvar", compensacao_falha=True, **portas)

    with pytest.raises(ConflitoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert comando.passos[-1] == "compensar"


async def test_sucesso_nao_compensa(portas) -> None:
    comando = _ComandoComCompensacao(_Entidade(), **portas)

    await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert "compensar" not in comando.passos


# ------------------------------------------------ variante de criação
@dataclass(frozen=True)
class _Criada(_Alterada):
    pass


_Criada.OPERACAO = "teste.criar"


class _ComandoCriacao(ComandoCriacaoAuditado[_Entidade, _Dados, str]):
    def __init__(self, falhar_em: str | None = None, eventos: tuple[EventoDominio, ...] = (), **portas: Any) -> None:
        super().__init__(**portas)
        self.falhar_em, self.eventos = falhar_em, eventos
        self.passos: list[str] = []
        self.salvas: list[_Entidade] = []

    def _passo(self, nome: str) -> None:
        self.passos.append(nome)
        if self.falhar_em == nome:
            raise ConflitoError(f"falha em {nome}", chave="teste.falha")

    def _autorizar(self, ator: Ator) -> None:
        self._passo("autorizar")

    async def _criar(self, ator: Ator, dados: _Dados, agora: datetime) -> tuple[_Entidade, EventoAuditoria]:
        self._passo("criar")
        entidade = _Entidade(id=dados.entidade_id, valor=dados.valor)
        return entidade, _Criada(entidade.id, entidade.valor)

    async def _salvar(self, entidade: _Entidade) -> None:
        self._passo("salvar")
        self.salvas.append(entidade)

    async def _efeitos_na_transacao(self, entidade: _Entidade, agora: datetime) -> tuple[EventoDominio, ...]:
        self._passo("efeitos")
        return self.eventos

    async def _saida(self, entidade: _Entidade, ator: Ator, agora: datetime) -> str:
        self._passo("saida")
        return entidade.valor


async def test_criacao_executa_os_passos_na_ordem_audita_e_publica_apos_o_commit(portas) -> None:
    eventos = (_evento(),)
    comando = _ComandoCriacao(eventos=eventos, **portas)
    entidade_id = uuid4()

    saida = await comando.executar(DELEGADO, _Dados(entidade_id, "novo"))

    assert saida == "novo"
    assert comando.passos == ["autorizar", "criar", "salvar", "efeitos", "saida"]
    assert [e.id for e in comando.salvas] == [entidade_id]
    assert portas["auditoria"].eventos == [_Criada(entidade_id, "novo")]
    assert portas["auditoria"].registros[0].operacao == "teste.criar"
    assert portas["uow"].commits == 1 and portas["publicador"].eventos == list(eventos)


async def test_criacao_sem_autorizacao_nao_cria_nada(portas) -> None:
    comando = _ComandoCriacao(falhar_em="autorizar", **portas)

    with pytest.raises(ConflitoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert comando.passos == ["autorizar"] and portas["uow"].rollbacks == 0


@pytest.mark.parametrize("passo", ["criar", "salvar", "efeitos"])
async def test_criacao_com_falha_na_transacao_desfaz_sem_auditoria_publicada(portas, passo) -> None:
    comando = _ComandoCriacao(falhar_em=passo, eventos=(_evento(),), **portas)

    with pytest.raises(ConflitoError):
        await comando.executar(DELEGADO, _Dados(uuid4(), "x"))

    assert (portas["uow"].commits, portas["uow"].rollbacks) == (0, 1)
    assert portas["publicador"].eventos == []


# ------------------------------------------------ adesão: comandos auditados escritos à mão (P11)
@pytest.mark.parametrize(
    ("modulo", "classe", "base"),
    [
        ("application.use_cases.viatura.confirmar_chegada_viatura", "ConfirmarChegadaViatura", ComandoAuditado),
        ("application.use_cases.laudo.solicitar_laudo", "SolicitarLaudo", ComandoCriacaoAuditado),
        ("application.use_cases.medida_protetiva.conceder_medida", "ConcederMedida", ComandoCriacaoAuditado),
    ],
)
def test_comandos_auditados_seguem_o_template(modulo: str, classe: str, base: type) -> None:
    import importlib

    assert issubclass(getattr(importlib.import_module(modulo), classe), base)
