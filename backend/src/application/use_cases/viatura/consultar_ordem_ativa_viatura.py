"""Caso de uso: ConsultarOrdemAtivaViatura (RF02 / UC02, passo 8).

Permite ao terminal embarcado da viatura (autenticado por ``X-Credencial-Dispositivo``)
receber os dados mínimos do destino da ordem ativa: número da ordem, protocolo, natureza,
endereço e coordenadas da ocorrência.
"""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.interface_gerir_viaturas import (
    InterfaceConsultarOrdemAtivaViatura,
    OrdemAtivaViaturaOutput,
)
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.repositorio_ordem_despacho import RepositorioOrdemDespacho
from application.ports.outbound.repositorio_viatura import RepositorioViatura
from application.use_cases.viatura._comum import carregar_viatura


class ConsultarOrdemAtivaViatura(InterfaceConsultarOrdemAtivaViatura):
    """Consulta a ordem ativa vinculada à viatura junto com o destino da ocorrência."""

    def __init__(
        self,
        viaturas: RepositorioViatura,
        ordens: RepositorioOrdemDespacho,
        ocorrencias: RepositorioOcorrencia,
    ) -> None:
        self._viaturas = viaturas
        self._ordens = ordens
        self._ocorrencias = ocorrencias

    async def executar(self, viatura_id: UUID) -> OrdemAtivaViaturaOutput | None:
        viatura = await carregar_viatura(self._viaturas, viatura_id)
        ordem = await self._ordens.buscar_ativa_por_viatura(viatura.id)
        if ordem is None:
            return None
        ocorrencia = await self._ocorrencias.buscar_por_id(ordem.ocorrencia_id)
        if ocorrencia is None:
            return None
        return OrdemAtivaViaturaOutput(
            ordem_id=ordem.id,
            numero_ordem=ordem.numero,
            ocorrencia_id=ocorrencia.id,
            numero_protocolo=ocorrencia.numero_protocolo,
            natureza=ocorrencia.natureza,
            localizacao=ocorrencia.localizacao,
            latitude=ocorrencia.coordenada.latitude,
            longitude=ocorrencia.coordenada.longitude,
            prioridade=ocorrencia.prioridade.value,
            observacoes=ordem.observacoes,
            apoio=ordem.apoio,
            criada_em=ordem.criada_em.isoformat(),
        )
