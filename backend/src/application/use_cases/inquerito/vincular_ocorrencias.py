"""Caso de uso: Vincular Ocorrências a Inquérito (RF06 / UC06 / sq06)."""
from __future__ import annotations

from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_inqueritos import (
    InqueritoOutput,
    InterfaceVincularOcorrenciasInquerito,
    VincularOcorrenciasInput,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.inquerito._comum import carregar_inquerito, resumos_das_ocorrencias
from application.use_cases.inquerito._mapeadores import para_inquerito_output
from domain.inquerito.auditoria import OcorrenciasVinculadasAoInquerito
from domain.inquerito.entity import Inquerito
from domain.ocorrencia.entity import Ocorrencia
from domain.usuario.permissoes import Permissao


class VincularOcorrenciasInquerito(InterfaceVincularOcorrenciasInquerito):
    def __init__(
        self,
        repositorio_inquerito: RepositorioInquerito,
        repositorio_ocorrencia: RepositorioOcorrencia,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        self._repo_inquerito = repositorio_inquerito
        self._repo_ocorrencia = repositorio_ocorrencia
        self._relogio = relogio
        self._uow = uow
        self._auditoria = auditoria

    async def executar(self, ator: Ator, dados: VincularOcorrenciasInput) -> InqueritoOutput:
        ator.exigir(Permissao.GERIR_INQUERITOS, "Apenas o Delegado de Polícia pode vincular ocorrências a inquérito.", chave="inquerito.apenas_delegado")
        inquerito = await carregar_inquerito(self._repo_inquerito, dados.inquerito_id)
        agora = self._relogio.agora()
        ocorrencias = [await self._carregar_vinculavel(oc_id, inquerito) for oc_id in dados.ocorrencias_ids]
        async with self._uow:
            for oc in ocorrencias:
                oc.vincular_inquerito(inquerito.id, agora)
                inquerito.vincular_ocorrencia(oc.id, agora)
                await self._repo_ocorrencia.salvar(oc)
            await self._repo_inquerito.salvar(inquerito)
            await self._auditoria.registrar(
                OcorrenciasVinculadasAoInquerito.de(inquerito, novas=dados.ocorrencias_ids), ator.contexto_auditoria(agora)
            )
            await self._uow.commit()
        return await self._saida(inquerito)

    async def _carregar_vinculavel(self, oc_id: UUID, inquerito: Inquerito) -> Ocorrencia:
        oc = await obter_ou_falhar(
            self._repo_ocorrencia.buscar_por_id, oc_id, f"Ocorrência {oc_id} não encontrada.", chave="ocorrencia.nao_encontrada", ocorrencia_id=str(oc_id)
        )
        oc.exigir_vinculavel(inquerito.id)
        return oc

    async def _saida(self, inquerito: Inquerito) -> InqueritoOutput:
        """Devolve o inquérito com todas as ocorrências vinculadas (não só as desta chamada)."""
        return para_inquerito_output(inquerito, await resumos_das_ocorrencias(self._repo_ocorrencia, inquerito))
