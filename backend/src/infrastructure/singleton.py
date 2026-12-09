from __future__ import annotations

import threading
from collections.abc import Callable


class Singleton[T]:
    """Guarda a instância única produzida por ``fabrica`` (criada no primeiro ``__call__``)."""

    def __init__(self, fabrica: Callable[[], T]) -> None:
        self._fabrica = fabrica
        self._instancia: T | None = None
        self._criada = False
        self._trava = threading.Lock()

    def __call__(self) -> T:
        if not self._criada:
            with self._trava:
                if not self._criada:
                    self._instancia = self._fabrica()
                    self._criada = True
        return self._instancia

    @property
    def criada(self) -> bool:
        return self._criada

    def se_existir(self) -> T | None:
        """A instância, se já criada; nunca dispara a fábrica"""
        return self._instancia if self._criada else None

    def redefinir(self) -> None:
        with self._trava:
            self._instancia = None
            self._criada = False
