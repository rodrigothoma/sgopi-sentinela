"""Caso de uso: Vincular Ocorrências a Inquérito (RF06 / UC06 / sq06)."""
from __future__ import annotations

from datetime import datetime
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
from application.use_cases.inquerito._comum import resumos_vinculados
from application.use_cases.inquerito._mapeadores import para_inquerito_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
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

    async def executar(self, ator: Ator, input_dto: VincularOcorrenciasInput) -> InqueritoOutput:
        ator.exigir(Permissao.GERIR_INQUERITOS, "Apenas o Delegado de Polícia pode vincular ocorrências a inquérito.", chave="inquerito.apenas_delegado")
        inquerito = await obter_ou_falhar(
            self._repo_inquerito.buscar_por_id,
            input_dto.inquerito_id,
            "Inquérito não encontrado.",
            chave="inquerito.nao_encontrado",
            inquerito_id=str(input_dto.inquerito_id),
        )
        agora = self._relogio.agora()
        ocorrencias = [await self._carregar_vinculavel(oc_id, inquerito) for oc_id in input_dto.ocorrencias_ids]
        async with self._uow:
            for oc in ocorrencias:
                oc.vincular_inquerito(inquerito.id, agora)
                inquerito.vincular_ocorrencia(oc.id, agora)
                await self._repo_ocorrencia.salvar(oc)
            await self._repo_inquerito.salvar(inquerito)
            await self._auditoria.registrar(_auditoria_vinculo(ator, inquerito, input_dto, agora))
            await self._uow.commit()
        return await self._saida(inquerito)

    async def _carregar_vinculavel(self, oc_id: UUID, inquerito: Inquerito) -> Ocorrencia:
        oc = await obter_ou_falhar(
            self._repo_ocorrencia.buscar_por_id,
            oc_id,
            f"Ocorrência {oc_id} não encontrada.",
            chave="ocorrencia.nao_encontrada",
            ocorrencia_id=str(oc_id),
        )
        oc.exigir_vinculavel(inquerito.id)
        return oc

    async def _saida(self, inquerito: Inquerito) -> InqueritoOutput:
        """Devolve o inquérito com todas as ocorrências vinculadas (não só as desta chamada)."""
        return para_inquerito_output(inquerito, await resumos_vinculados(self._repo_ocorrencia, inquerito))


def _auditoria_vinculo(ator: Ator, inquerito: Inquerito, dados: VincularOcorrenciasInput, agora: datetime) -> RegistroAuditoria:
    return RegistroAuditoria(
        quem=ator.id,
        quando=agora,
        operacao=OperacaoAuditada.INQUERITO_VINCULAR_OCORRENCIAS,
        entidade=EntidadeAuditada.INQUERITO,
        entidade_id=str(inquerito.id),
        dados_depois={
            "numero": inquerito.numero,
            "novas_vinculadas": [str(x) for x in dados.ocorrencias_ids],
            "total_vinculadas": len(inquerito.ocorrencias_ids),
        },
        ip=ator.ip,
    )
