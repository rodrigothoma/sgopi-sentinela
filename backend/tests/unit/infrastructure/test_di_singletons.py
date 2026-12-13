"""Ciclo de vida dos singletons do composition root (P03 da análise de padrões).

Importar ``infrastructure.di`` não pode criar adapters nem tarefas de longa duração; eles
nascem no primeiro uso, são únicos por processo e o ``lifespan`` da aplicação os encerra.
"""
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

import infrastructure.di as di
from domain.shared.eventos import EventoDominio

BACKEND = Path(__file__).resolve().parents[3]


def test_importar_o_di_nao_cria_nenhum_singleton() -> None:
    """Processo limpo: o import do módulo não pode ter efeito colateral."""
    codigo = (
        "import infrastructure.di as di\n"
        "criados = [nome for nome, s in di.SINGLETONS.items() if s.criada]\n"
        "print(','.join(criados) or 'nenhum')\n"
    )
    saida = subprocess.run(
        [sys.executable, "-c", codigo], cwd=BACKEND, env={"PYTHONPATH": "src"}, capture_output=True, text=True, check=True
    )

    assert saida.stdout.strip() == "nenhum"


def test_o_modulo_nao_expoe_instancias_globais() -> None:
    for nome in ("publicador_eventos", "relogio_sistema", "simulador", "gerador_ocorrencias", "orquestrador_despacho"):
        assert not hasattr(di, nome), f"{nome} voltou a ser criado no import"


def test_cada_fabrica_devolve_sempre_a_mesma_instancia() -> None:
    di.redefinir_singletons()
    try:
        for fabrica in (di.get_relogio, di.get_publicador, di.get_gerenciador_conexoes, di.get_limitador_login, di.get_simulador):
            assert fabrica() is fabrica()
    finally:
        di.redefinir_singletons()


async def test_publicador_entrega_eventos_ao_gerenciador_de_conexoes(monkeypatch) -> None:
    """O fan-out para os painéis (RF02) é ligado quando o publicador nasce."""
    di.redefinir_singletons()
    recebidos: list[EventoDominio] = []

    async def transmitir(evento: EventoDominio) -> None:
        recebidos.append(evento)

    monkeypatch.setattr(di.get_gerenciador_conexoes(), "transmitir", transmitir)
    try:
        evento = EventoDominio(tipo="TESTE", ocorrido_em=di.get_relogio().agora())
        await di.get_publicador().publicar(evento)
        assert recebidos == [evento]
    finally:
        di.redefinir_singletons()


async def test_encerrar_so_desliga_tarefas_criadas_e_libera_os_singletons() -> None:
    di.redefinir_singletons()
    simulador = di.get_simulador()

    await di.encerrar_singletons()

    assert simulador.ligado is False
    assert not any(s.criada for s in di.SINGLETONS.values())


def test_lifespan_da_aplicacao_encerra_os_singletons() -> None:
    from main import criar_app

    di.redefinir_singletons()
    with TestClient(criar_app()):
        relogio = di.get_relogio()
        assert di.SINGLETONS["relogio"].criada is True
    assert di.SINGLETONS["relogio"].criada is False
    assert di.get_relogio() is not relogio
    di.redefinir_singletons()
