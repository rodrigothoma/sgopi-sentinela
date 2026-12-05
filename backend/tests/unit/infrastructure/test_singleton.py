"""Singleton preguiçoso e thread-safe do composition root (P03 da análise de padrões)."""
import threading
import time

from infrastructure.singleton import Singleton


class _Contador:
    def __init__(self) -> None:
        self.chamadas = 0

    def fabricar(self) -> object:
        self.chamadas += 1
        return object()


def test_nao_cria_a_instancia_antes_do_primeiro_uso() -> None:
    contador = _Contador()

    singleton = Singleton(contador.fabricar)

    assert contador.chamadas == 0
    assert singleton.criada is False


def test_devolve_sempre_a_mesma_instancia() -> None:
    contador = _Contador()
    singleton = Singleton(contador.fabricar)

    primeira, segunda = singleton(), singleton()

    assert primeira is segunda
    assert contador.chamadas == 1
    assert singleton.criada is True


def test_acesso_concorrente_cria_uma_unica_instancia() -> None:
    """O FastAPI resolve dependências síncronas num threadpool: duas requisições podem
    pedir o singleton ao mesmo tempo, antes de ele existir."""
    chamadas: list[int] = []

    def fabrica_lenta() -> object:
        chamadas.append(1)
        time.sleep(0.05)
        return object()

    singleton = Singleton(fabrica_lenta)
    largada = threading.Barrier(16)
    instancias: list[object] = []

    def pedir() -> None:
        largada.wait()
        instancias.append(singleton())

    threads = [threading.Thread(target=pedir) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(chamadas) == 1
    assert len({id(i) for i in instancias}) == 1


def test_redefinir_descarta_a_instancia_e_a_proxima_chamada_cria_outra() -> None:
    contador = _Contador()
    singleton = Singleton(contador.fabricar)
    antiga = singleton()

    singleton.redefinir()

    assert singleton.criada is False
    assert singleton() is not antiga
    assert contador.chamadas == 2


def test_se_existir_nao_cria_a_instancia() -> None:
    contador = _Contador()
    singleton = Singleton(contador.fabricar)

    assert singleton.se_existir() is None
    assert contador.chamadas == 0
    criada = singleton()
    assert singleton.se_existir() is criada
