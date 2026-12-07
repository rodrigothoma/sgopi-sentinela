"""Fakes de laudo pericial, inquérito e armazenamento de arquivos (cópias profundas, como o SQL)."""
import copy
from uuid import UUID

from application.ports.outbound.armazenamento_arquivos import ArmazenamentoArquivos
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_laudo import RepositorioLaudoPericial
from domain.inquerito.entity import Inquerito, StatusInquerito
from domain.laudo.entity import LaudoPericial, StatusLaudo


class RepositorioLaudoFake(RepositorioLaudoPericial):
    def __init__(self) -> None:
        self._store: dict[UUID, LaudoPericial] = {}

    async def salvar(self, laudo: LaudoPericial) -> None:
        self._store[laudo.id] = copy.deepcopy(laudo)

    async def buscar_por_id(self, laudo_id: UUID) -> LaudoPericial | None:
        laudo = self._store.get(laudo_id)
        return copy.deepcopy(laudo) if laudo else None

    async def buscar_por_referencia(self, numero_referencia: str) -> LaudoPericial | None:
        laudo = next((laudo for laudo in self._store.values() if laudo.numero_referencia == numero_referencia), None)
        return copy.deepcopy(laudo) if laudo else None

    async def listar(
        self,
        status: list[StatusLaudo] | None = None,
        ocorrencia_id: UUID | None = None,
        inquerito_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LaudoPericial], int]:
        itens = [
            laudo for laudo in self._store.values()
            if (not status or laudo.status in status)
            and (ocorrencia_id is None or laudo.ocorrencia_id == ocorrencia_id)
            and (inquerito_id is None or laudo.inquerito_id == inquerito_id)
        ]
        itens.sort(key=lambda laudo: laudo.solicitado_em, reverse=True)
        return [copy.deepcopy(laudo) for laudo in itens[offset : offset + limit]], len(itens)


class RepositorioInqueritoFake(RepositorioInquerito):
    def __init__(self) -> None:
        self._store: dict[UUID, Inquerito] = {}

    async def salvar(self, inquerito: Inquerito) -> None:
        self._store[inquerito.id] = copy.deepcopy(inquerito)

    async def buscar_por_id(self, inquerito_id: UUID) -> Inquerito | None:
        inquerito = self._store.get(inquerito_id)
        return copy.deepcopy(inquerito) if inquerito else None

    async def buscar_por_numero(self, numero: str) -> Inquerito | None:
        inquerito = next((i for i in self._store.values() if i.numero == numero), None)
        return copy.deepcopy(inquerito) if inquerito else None

    async def listar(
        self, status: list[StatusInquerito] | None = None, limit: int = 50, offset: int = 0
    ) -> tuple[list[Inquerito], int]:
        itens = [i for i in self._store.values() if not status or i.status in status]
        itens.sort(key=lambda i: i.data_abertura, reverse=True)
        return [copy.deepcopy(i) for i in itens[offset : offset + limit]], len(itens)


class ArmazenamentoArquivosFake(ArmazenamentoArquivos):
    def __init__(self) -> None:
        self.arquivos: dict[str, bytes] = {}
        self.removidos: list[str] = []
        self._gravados = 0

    async def salvar(self, conteudo: bytes, nome_original: str) -> str:
        self._gravados += 1
        chave = f"arquivo-{self._gravados}"
        self.arquivos[chave] = conteudo
        return chave

    async def ler(self, chave: str) -> bytes | None:
        return self.arquivos.get(chave)

    async def remover(self, chave: str) -> None:
        if self.arquivos.pop(chave, None) is not None:
            self.removidos.append(chave)
