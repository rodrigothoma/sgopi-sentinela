"""Casos de uso: Consultar / Listar Medidas Protetivas (RF09 / UC09)."""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_medidas_protetivas import (
    InterfaceListarMedidas,
    MedidaProtetivaOutput,
)
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_medida_protetiva import RepositorioMedidaProtetiva
from application.use_cases.medida_protetiva._mapeadores import para_medida_output
from domain.medida_protetiva.entity import StatusMedida
from domain.shared.tempo import data_operacional
from domain.usuario.permissoes import Permissao


class ConsultarMedidas(InterfaceListarMedidas):
    def __init__(
        self,
        repositorio_medida: RepositorioMedidaProtetiva,
        relogio: Relogio,
    ) -> None:
        self._repo_medida = repositorio_medida
        self._relogio = relogio

    async def executar(
        self,
        ator: Ator,
        status: list[str] | None = None,
        ocorrencia_id: UUID | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[MedidaProtetivaOutput], int]:
        ator.exigir(Permissao.CONSULTAR_MEDIDAS, "Usuário sem permissão para consultar medidas protetivas.", chave="medida.consulta_negada")

        status_enums: list[StatusMedida] | None = None
        if status:
            status_enums = [StatusMedida(s) for s in status if s in StatusMedida.__members__]

        medidas, total = await self._repo_medida.listar(
            status=status_enums,
            ocorrencia_id=ocorrencia_id,
            limit=limit,
            offset=offset,
        )

        hoje = data_operacional(self._relogio.agora())
        outputs = [para_medida_output(m, hoje=hoje) for m in medidas]
        return outputs, total
