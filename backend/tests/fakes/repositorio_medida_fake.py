"""Fake em memória do repositório de Medidas Protetivas (RF09), com o controle de versão do adaptador SQL."""
import copy
from uuid import UUID

from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from domain.medida_protetiva.entity import MedidaProtetiva, StatusMedida
from tests.fakes.controle_versao import ControleVersaoFake


class RepositorioMedidaProtetivaFake(RepositorioMedidaProtetiva):
    def __init__(self) -> None:
        self._store: dict[UUID, MedidaProtetiva] = {}
        self._versoes = ControleVersaoFake()

    def _copia(self, medida: MedidaProtetiva) -> MedidaProtetiva:
        return self._versoes.ao_carregar(copy.deepcopy(medida))

    async def salvar(self, medida: MedidaProtetiva) -> None:
        self._versoes.verificar(medida, self._store.get(medida.id))
        self._store[medida.id] = copy.deepcopy(medida)
        self._versoes.ao_salvar(medida)

    async def buscar_por_id(self, medida_id: UUID) -> MedidaProtetiva | None:
        medida = self._store.get(medida_id)
        return self._copia(medida) if medida else None

    async def buscar_por_referencia(self, numero_referencia: str) -> MedidaProtetiva | None:
        return next((self._copia(m) for m in self._store.values() if m.numero_referencia == numero_referencia), None)

    async def listar(
        self,
        status: list[StatusMedida] | None = None,
        ocorrencia_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MedidaProtetiva], int]:
        itens = [m for m in self._store.values() if (not status or m.status in status) and (not ocorrencia_id or m.ocorrencia_id == ocorrencia_id)]
        itens.sort(key=lambda m: m.criada_em, reverse=True)
        return [self._copia(m) for m in itens[offset : offset + limit]], len(itens)
