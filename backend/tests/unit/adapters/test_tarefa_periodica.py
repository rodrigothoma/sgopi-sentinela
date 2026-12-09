"""TarefaPeriodica (P28): ciclo de vida único das tarefas de fundo do simulador.

ligar (com pré-condição) → laço [ciclo → espera] → desligar com prazo; erros do ciclo nunca
derrubam o laço; ``tick`` conta o ciclo e devolve quantas ações ele executou.
"""
from __future__ import annotations

import asyncio
import inspect
from typing import Any, ClassVar

import pytest

from adapters.inbound.simulador.gerador_ocorrencias import GeradorOcorrencias
from adapters.inbound.simulador.orquestrador_despacho import OrquestradorDespacho
from adapters.inbound.simulador.simulador_telemetria import SimuladorTelemetria
from adapters.inbound.simulador.tarefa_periodica import TarefaPeriodica


class _Tarefa(TarefaPeriodica):
    NOME: ClassVar[str] = "tarefa-teste"

    def __init__(self, intervalo_segundos: float = 0.01, *, pode_iniciar: bool = True, falhar: bool = False) -> None:
        super().__init__(intervalo_segundos)
        self.pode, self.falhar = pode_iniciar, falhar
        self.ciclos: list[int] = []
        self.acoes = 0

    async def _pode_iniciar(self) -> bool:
        return self.pode

    async def _ciclo(self) -> int:
        self.ciclos.append(self.ticks)
        if self.falhar:
            raise RuntimeError("ciclo falhou")
        return 2

    def _apos_ciclo(self, acoes: int) -> None:
        self.acoes += acoes

    def _status_especifico(self) -> dict[str, Any]:
        return {"acoes": self.acoes}


async def _ate_ticks(tarefa: TarefaPeriodica, minimo: int) -> None:
    """Espera o laço rodar ``minimo`` ciclos (prazo generoso: não depende da carga da máquina)."""
    async def _esperar() -> None:
        while tarefa.ticks < minimo:
            await asyncio.sleep(0.005)

    await asyncio.wait_for(_esperar(), timeout=5.0)


class _EsperaPrimeiro(_Tarefa):
    ESPERAR_ANTES_DO_PRIMEIRO_CICLO: ClassVar[bool] = True


async def test_tick_conta_o_ciclo_devolve_as_acoes_e_chama_o_gancho() -> None:
    tarefa = _Tarefa()

    assert await tarefa.tick() == 2

    assert (tarefa.ticks, tarefa.acoes) == (1, 2)


async def test_tick_que_falha_ainda_conta_e_registra_zero_acoes() -> None:
    tarefa = _Tarefa(falhar=True)

    with pytest.raises(RuntimeError):
        await tarefa.tick()

    assert (tarefa.ticks, tarefa.acoes) == (1, 0)


async def test_status_tem_campos_comuns_e_os_especificos() -> None:
    tarefa = _Tarefa(intervalo_segundos=3.0)
    await tarefa.tick()

    assert tarefa.status() == {"ligado": False, "intervalo_segundos": 3.0, "ticks": 1, "acoes": 2}


async def test_ligar_e_idempotente_e_desligar_para_o_laco() -> None:
    tarefa = _Tarefa()

    assert await tarefa.ligar() is True
    assert await tarefa.ligar() is True
    await _ate_ticks(tarefa, 2)
    await tarefa.desligar()

    assert not tarefa.ligado and tarefa.ticks >= 2
    ticks = tarefa.ticks
    await asyncio.sleep(0.03)
    assert tarefa.ticks == ticks


async def test_sem_pre_condicao_nao_liga() -> None:
    tarefa = _Tarefa(pode_iniciar=False)

    assert await tarefa.ligar() is False
    assert not tarefa.ligado


async def test_erro_no_ciclo_nao_derruba_o_laco() -> None:
    tarefa = _Tarefa(falhar=True)

    await tarefa.ligar()
    await _ate_ticks(tarefa, 2)
    assert tarefa.ligado
    await tarefa.desligar()

    assert tarefa.ticks >= 2


async def test_primeiro_ciclo_imediato_ou_apos_o_intervalo() -> None:
    imediata, adiada = _Tarefa(intervalo_segundos=10.0), _EsperaPrimeiro(intervalo_segundos=10.0)

    await imediata.ligar()
    await adiada.ligar()
    await asyncio.sleep(0.02)
    await imediata.desligar()
    await adiada.desligar()

    assert (imediata.ticks, adiada.ticks) == (1, 0)


async def test_desligar_sem_ligar_nao_faz_nada() -> None:
    await _Tarefa().desligar()


def test_intervalo_abaixo_do_minimo_e_recusado() -> None:
    class _ComMinimo(_Tarefa):
        INTERVALO_MINIMO_SEGUNDOS: ClassVar[float] = 1.0

    with pytest.raises(ValueError):
        _ComMinimo(intervalo_segundos=0.5)


@pytest.mark.parametrize("classe", [SimuladorTelemetria, GeradorOcorrencias, OrquestradorDespacho])
def test_as_tres_tarefas_seguem_o_mesmo_contrato(classe: type) -> None:
    assert issubclass(classe, TarefaPeriodica)
    assert inspect.iscoroutinefunction(classe.ligar)
    assert classe.ligar is TarefaPeriodica.ligar
    assert classe.desligar is TarefaPeriodica.desligar
    assert classe.tick is TarefaPeriodica.tick
