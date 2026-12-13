"""
TarefaPeriodica — Template Method das tarefas de fundo da demonstração (P28).

Simulador de telemetria, gerador de ocorrências e orquestrador de despacho são *driving
adapters* que repetem um ciclo em intervalo fixo. O ciclo de vida é o mesmo para os três e
fica aqui:

    ligar → [_pode_iniciar?] → laço { [espera] → tick → espera } → desligar

``tick`` também é fixo: conta o ciclo, chama ``_ciclo`` (o que cada tarefa faz) e entrega o
número de ações ao gancho ``_apos_ciclo``. Erros do ciclo são registrados e nunca derrubam o
laço; ``desligar`` espera o ciclo em curso por até ``TEMPO_MAXIMO_DESLIGAMENTO_SEGUNDOS`` e
então cancela.
"""
from __future__ import annotations

import asyncio
import logging
from abc import ABC, abstractmethod
from typing import Any, ClassVar

log = logging.getLogger("sgopi.tarefa_periodica")

TEMPO_MAXIMO_DESLIGAMENTO_SEGUNDOS = 2.0


class TarefaPeriodica(ABC):
    """Esqueleto de uma tarefa assíncrona periódica, ligada e desligada sob demanda.

    Subclasses definem ``NOME`` (nome da task e dos logs), ``_ciclo`` e ``_status_especifico``;
    os ganchos ``_pode_iniciar`` e ``_apos_ciclo`` são opcionais.
    """

    NOME: ClassVar[str]
    INTERVALO_MINIMO_SEGUNDOS: ClassVar[float] = 0.0
    ESPERAR_ANTES_DO_PRIMEIRO_CICLO: ClassVar[bool] = False

    def __init__(self, intervalo_segundos: float) -> None:
        if intervalo_segundos < self.INTERVALO_MINIMO_SEGUNDOS:
            raise ValueError(f"intervalo de {self.NOME} deve ser >= {self.INTERVALO_MINIMO_SEGUNDOS:g}s.")
        self.intervalo = intervalo_segundos
        self.ticks = 0
        self._tarefa: asyncio.Task[None] | None = None
        self._parar_event = asyncio.Event()

    # ------------------------------------------------------------ ciclo de vida (fixo)
    @property
    def ligado(self) -> bool:
        return self._tarefa is not None and not self._tarefa.done()

    def status(self) -> dict[str, Any]:
        return {"ligado": self.ligado, "intervalo_segundos": self.intervalo, "ticks": self.ticks, **self._status_especifico()}

    async def ligar(self) -> bool:
        """Liga o laço; devolve ``False`` (e não inicia) quando a pré-condição da tarefa falha."""
        if self.ligado:
            return True
        if not await self._pode_iniciar():
            return False
        self._parar_event.clear()
        self._tarefa = asyncio.create_task(self._laco(), name=self.NOME)
        log.info("%s ligado (intervalo %.1fs)", self.NOME, self.intervalo)
        return True

    async def desligar(self) -> None:
        if self._tarefa is None:
            return
        self._parar_event.set()
        if not self._tarefa.done():
            try:
                await asyncio.wait_for(asyncio.shield(self._tarefa), timeout=TEMPO_MAXIMO_DESLIGAMENTO_SEGUNDOS)
            except TimeoutError:
                self._tarefa.cancel()
                try:
                    await self._tarefa
                except asyncio.CancelledError:
                    pass
        self._tarefa = None
        log.info("%s desligado após %d ticks (%s)", self.NOME, self.ticks, self._status_especifico())

    async def tick(self) -> int:
        """Um ciclo: devolve quantas ações executou (0 quando ficou ocioso)."""
        acoes = 0
        try:
            acoes = await self._ciclo()
            return acoes
        finally:
            self.ticks += 1
            self._apos_ciclo(acoes)

    async def _laco(self) -> None:
        if self.ESPERAR_ANTES_DO_PRIMEIRO_CICLO and await self._aguardar_intervalo():
            return
        while not self._parar_event.is_set():
            try:
                await self.tick()
            except Exception:
                log.exception("%s: ciclo falhou; segue no próximo", self.NOME)
            if await self._aguardar_intervalo():
                return

    async def _aguardar_intervalo(self) -> bool:
        """Espera o intervalo; devolve ``True`` se o desligamento foi pedido durante a espera."""
        try:
            await asyncio.wait_for(self._parar_event.wait(), timeout=self.intervalo)
            return True
        except TimeoutError:
            return False

    # ------------------------------------------------------------ passos variáveis
    @abstractmethod
    async def _ciclo(self) -> int:
        """O trabalho de um ciclo; devolve o número de ações executadas."""

    @abstractmethod
    def _status_especifico(self) -> dict[str, Any]:
        """Contadores e parâmetros próprios da tarefa, somados ao ``status()`` comum."""

    async def _pode_iniciar(self) -> bool:
        """Pré-condição para ligar (ex.: usuários do seed presentes). Padrão: sempre pode."""
        return True

    def _apos_ciclo(self, acoes: int) -> None:
        """Atualiza contadores próprios ao fim de cada ciclo (inclusive o que falhou, com 0 ações)."""
        return None
