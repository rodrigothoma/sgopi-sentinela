"""Fake em memória do repositório de Laudos Periciais (RF07), com o controle de versão do adaptador SQL."""
import copy
from uuid import UUID

from application.ports.outbound.repositorio_laudo import RepositorioLaudoPericial
from domain.laudo.entity import LaudoPericial, StatusLaudo
from tests.fakes.controle_versao import ControleVersaoFake


class RepositorioLaudoPericialFake(RepositorioLaudoPericial):
    def __init__(self) -> None:
        self._store: dict[UUID, LaudoPericial] = {}
        self._versoes = ControleVersaoFake()

    def _copia(self, laudo: LaudoPericial) -> LaudoPericial:
        return self._versoes.ao_carregar(copy.deepcopy(laudo))

    async def salvar(self, laudo: LaudoPericial) -> None:
        self._versoes.verificar(laudo, self._store.get(laudo.id))
        self._store[laudo.id] = copy.deepcopy(laudo)
        self._versoes.ao_salvar(laudo)

    async def buscar_por_id(self, laudo_id: UUID) -> LaudoPericial | None:
        laudo = self._store.get(laudo_id)
        return self._copia(laudo) if laudo else None

    async def buscar_por_referencia(self, numero_referencia: str) -> LaudoPericial | None:
        return next((self._copia(lp) for lp in self._store.values() if lp.numero_referencia == numero_referencia), None)

    async def listar(
        self,
        status: list[StatusLaudo] | None = None,
        ocorrencia_id: UUID | None = None,
        inquerito_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LaudoPericial], int]:
        itens = [
            lp
            for lp in self._store.values()
            if lp.ativo
            and (not status or lp.status in status)
            and (not ocorrencia_id or lp.ocorrencia_id == ocorrencia_id)
            and (not inquerito_id or lp.inquerito_id == inquerito_id)
        ]
        itens.sort(key=lambda lp: lp.solicitado_em, reverse=True)
        return [self._copia(lp) for lp in itens[offset : offset + limit]], len(itens)
