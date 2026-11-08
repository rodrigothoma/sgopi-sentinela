"""Fakes das portas transversais (Relogio, GeradorNumeroSequencial, UnidadeDeTrabalho, Auditoria, Eventos)."""
from datetime import UTC, datetime, timedelta
from uuid import UUID

from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from domain.auditoria.entity import RegistroAuditoria
from domain.shared.eventos import EventoDominio
from domain.shared.numeracao import TipoNumeracao, formatar_numero


class RelogioFake(Relogio):
    def __init__(self, instante: datetime | None = None) -> None:
        self.instante = instante or datetime(2026, 9, 13, 12, 0, tzinfo=UTC)

    def agora(self) -> datetime:
        return self.instante

    def avancar(self, **delta: int) -> None:
        self.instante += timedelta(**delta)


class GeradorNumeroSequencialFake(GeradorNumeroSequencial):
    """Contador em memória por tipo e ano; `falhar=True` simula indisponibilidade do banco."""

    def __init__(self, falhar: bool = False) -> None:
        self.falhar = falhar
        self._contadores: dict[tuple[TipoNumeracao, int], int] = {}

    async def proximo(self, tipo: TipoNumeracao, ano: int) -> str:
        if self.falhar:
            raise RuntimeError(f"falha simulada ao gerar número de {tipo.name}")
        chave = (tipo, ano)
        self._contadores[chave] = self._contadores.get(chave, 0) + 1
        return formatar_numero(tipo, ano, self._contadores[chave])


class UnidadeDeTrabalhoFake(UnidadeDeTrabalho):
    def __init__(self) -> None:
        self.commits = 0
        self.rollbacks = 0

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1


class AuditoriaFake(PortaAuditoria):
    def __init__(self) -> None:
        self.registros: list[RegistroAuditoria] = []

    async def registrar(self, registro: RegistroAuditoria) -> None:
        self.registros.append(registro)

    async def listar(
        self,
        entidade: str | None = None,
        entidade_id: str | None = None,
        operacao: str | None = None,
        quem: UUID | None = None,
        limit: int = 100,
    ) -> list[RegistroAuditoria]:
        # Mesma ordem do adapter SQL: mais recentes primeiro (``quando`` desc).
        itens = sorted(self.registros, key=lambda r: r.quando, reverse=True)
        if entidade:
            itens = [r for r in itens if r.entidade == entidade]
        if entidade_id:
            itens = [r for r in itens if r.entidade_id == entidade_id]
        if operacao:
            itens = [r for r in itens if r.operacao == operacao]
        if quem:
            itens = [r for r in itens if r.quem == quem]
        return itens[:limit]

    def operacoes(self) -> list[str]:
        return [r.operacao for r in self.registros]


class PublicadorEventosFake(PublicadorEventos):
    def __init__(self) -> None:
        self.eventos: list[EventoDominio] = []

    async def publicar(self, evento: EventoDominio) -> None:
        self.eventos.append(evento)

    def tipos(self) -> list[str]:
        return [e.tipo for e in self.eventos]
