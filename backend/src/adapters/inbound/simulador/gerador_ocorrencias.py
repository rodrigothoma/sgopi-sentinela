"""
GeradorOcorrencias (Issue #55, RF01) — *driving adapter*: chama a mesma porta
que o formulário usa (``InterfaceRegistrarOcorrenciaPolicial``).

Gera ocorrências fictícias ``AGUARDANDO_REVISAO`` marcadas com
``MARCA_SIMULADO`` para a Fila do Delegado (após refresh). Painel/heatmap só
refletem após validação manual — fora de escopo: WS da fila e filtro do heatmap.
Primeira geração ocorre após o primeiro intervalo. Erros nunca derrubam o loop.
"""
from __future__ import annotations

import logging
import random
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any, ClassVar

from adapters.inbound.simulador.catalogo_demo import (
    CENARIOS_DEMO,
    COMUNICANTES_DEMO,
    MARCA_SIMULADO,
)
from adapters.inbound.simulador.tarefa_periodica import TarefaPeriodica
from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_registrar_ocorrencia_policial import (
    EnvolvidoInputDTO,
    InterfaceRegistrarOcorrenciaPolicial,
    RegistrarOcorrenciaInput,
    TipificacaoInputDTO,
)
from application.ports.outbound.relogio import Relogio

log = logging.getLogger("sgopi.gerador_ocorrencias")


class GeradorOcorrencias(TarefaPeriodica):
    """Tarefa periódica (``TarefaPeriodica``) que registra uma ocorrência fictícia por ciclo."""

    NOME: ClassVar[str] = "gerador-ocorrencias"
    INTERVALO_MINIMO_SEGUNDOS: ClassVar[float] = 1.0  # Issue #55
    ESPERAR_ANTES_DO_PRIMEIRO_CICLO: ClassVar[bool] = True  # ajuste 3

    def __init__(
        self,
        fabrica_contexto: Callable[[], AbstractAsyncContextManager[tuple[Ator | None, InterfaceRegistrarOcorrenciaPolicial]]],
        relogio: Relogio,
        intervalo_segundos: float = 120.0,
        semente: int | None = None,
    ) -> None:
        super().__init__(intervalo_segundos)
        self._fabrica = fabrica_contexto
        self._relogio = relogio
        self._rng = random.Random(semente)
        self.geradas = 0

    def _status_especifico(self) -> dict[str, Any]:
        return {"geradas": self.geradas}

    async def _pode_iniciar(self) -> bool:
        """Sem o usuário 'simulador-demo', loga 'rode o seed' e não inicia."""
        try:
            async with self._fabrica() as (ator, _):
                if ator is None:
                    log.warning("gerador: usuário 'simulador-demo' não encontrado — rode o seed; gerador não iniciado")
                    return False
        except Exception:
            log.exception("gerador: falha ao verificar ator; gerador não iniciado")
            return False
        return True

    async def _ciclo(self) -> int:
        """Registra uma ocorrência; devolve 1 se gerou, 0 caso contrário (nunca lança)."""
        try:
            async with self._fabrica() as (ator, registrar):
                if ator is None:
                    log.warning("gerador: usuário 'simulador-demo' não encontrado — rode o seed")
                    return 0
                await registrar.executar(ator, self._sortear_input())
                return 1
        except Exception:
            log.exception("gerador: falha ao registrar ocorrência fictícia")
            return 0

    def _apos_ciclo(self, acoes: int) -> None:
        self.geradas += acoes

    def _sortear_input(self) -> RegistrarOcorrenciaInput:
        cenario = self._rng.choice(CENARIOS_DEMO)
        comunicante = self._rng.choice(COMUNICANTES_DEMO)
        agora = self._relogio.agora()
        return RegistrarOcorrenciaInput(
            natureza=cenario.natureza,
            descricao=f"{MARCA_SIMULADO} {cenario.descricao_base}",
            localizacao=cenario.localizacao,
            latitude=cenario.coordenada.latitude,
            longitude=cenario.coordenada.longitude,
            data_hora_fato=agora,
            tipificacoes=(TipificacaoInputDTO(artigo=cenario.artigo, descricao=cenario.artigo_descricao),),
            envolvidos=(
                EnvolvidoInputDTO(nome=comunicante.nome, tipo="COMUNICANTE", documento=comunicante.documento),
            ),
        )
