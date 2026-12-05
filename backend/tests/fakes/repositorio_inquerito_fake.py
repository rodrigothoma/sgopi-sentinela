"""Fake em memória do repositório de Inquéritos (RF06), com o controle de versão do adaptador SQL."""
import copy
from uuid import UUID

from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from domain.inquerito.entity import Inquerito, StatusInquerito
from tests.fakes.controle_versao import ControleVersaoFake


class RepositorioInqueritoFake(RepositorioInquerito):
    def __init__(self) -> None:
        self._store: dict[UUID, Inquerito] = {}
        self._versoes = ControleVersaoFake()

    def _copia(self, inquerito: Inquerito) -> Inquerito:
        return self._versoes.ao_carregar(copy.deepcopy(inquerito))

    async def salvar(self, inquerito: Inquerito) -> None:
        self._versoes.verificar(inquerito, self._store.get(inquerito.id))
        self._store[inquerito.id] = copy.deepcopy(inquerito)
        self._versoes.ao_salvar(inquerito)

    async def buscar_por_id(self, inquerito_id: UUID) -> Inquerito | None:
        inquerito = self._store.get(inquerito_id)
        return self._copia(inquerito) if inquerito else None

    async def buscar_por_numero(self, numero: str) -> Inquerito | None:
        return next((self._copia(i) for i in self._store.values() if i.numero == numero), None)

    async def listar(
        self,
        status: list[StatusInquerito] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Inquerito], int]:
        itens = [i for i in self._store.values() if i.ativo and (not status or i.status in status)]
        itens.sort(key=lambda i: i.data_abertura, reverse=True)
        return [self._copia(i) for i in itens[offset : offset + limit]], len(itens)
