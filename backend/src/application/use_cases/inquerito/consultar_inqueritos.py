"""Casos de uso para consulta e conclusão de Inquéritos Policiais (RF06 / UC06)."""
from __future__ import annotations

from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_inqueritos import (
    ConcluirInqueritoInput,
    InqueritoOutput,
    InterfaceConcluirInquerito,
    InterfaceListarInqueritos,
    InterfaceObterInquerito,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_inquerito import RepositorioInquerito
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._base import ComandoAuditado
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.inquerito._comum import resumos_vinculados
from application.use_cases.inquerito._mapeadores import para_inquerito_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.inquerito.entity import Inquerito, StatusInquerito
from domain.usuario.permissoes import Permissao


class ListarInqueritos(InterfaceListarInqueritos):
    def __init__(
        self,
        repositorio_inquerito: RepositorioInquerito,
        repositorio_ocorrencia: RepositorioOcorrencia,
    ) -> None:
        self._repo_inquerito = repositorio_inquerito
        self._repo_ocorrencia = repositorio_ocorrencia

    async def executar(
        self,
        ator: Ator,
        status: list[str] | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[InqueritoOutput], int]:
        ator.exigir(Permissao.CONSULTAR_INQUERITOS, "Acesso restrito à autoridade policial ou supervisão.", chave="inquerito.acesso_negado")

        filtro_status = [StatusInquerito(s) for s in status] if status else None
        inqueritos, total = await self._repo_inquerito.listar(filtro_status, limit=limit, offset=offset)

        outputs = []
        for inq in inqueritos:
            resumos = await resumos_vinculados(self._repo_ocorrencia, inq)
            outputs.append(para_inquerito_output(inq, resumos))

        return outputs, total


class ObterInquerito(InterfaceObterInquerito):
    def __init__(
        self,
        repositorio_inquerito: RepositorioInquerito,
        repositorio_ocorrencia: RepositorioOcorrencia,
    ) -> None:
        self._repo_inquerito = repositorio_inquerito
        self._repo_ocorrencia = repositorio_ocorrencia

    async def executar(self, ator: Ator, inquerito_id: UUID) -> InqueritoOutput:
        ator.exigir(Permissao.CONSULTAR_INQUERITOS, "Acesso restrito à autoridade policial ou supervisão.", chave="inquerito.acesso_negado")

        inquerito = await obter_ou_falhar(
            self._repo_inquerito.buscar_por_id,
            inquerito_id,
            "Inquérito não encontrado.",
            chave="inquerito.nao_encontrado",
            inquerito_id=str(inquerito_id),
        )

        resumos = await resumos_vinculados(self._repo_ocorrencia, inquerito)

        return para_inquerito_output(inquerito, resumos)


class ConcluirInquerito(ComandoAuditado[Inquerito, ConcluirInqueritoInput, InqueritoOutput], InterfaceConcluirInquerito):
    operacao = OperacaoAuditada.INQUERITO_CONCLUIR
    entidade_auditada = EntidadeAuditada.INQUERITO

    def __init__(
        self,
        repositorio_inquerito: RepositorioInquerito,
        repositorio_ocorrencia: RepositorioOcorrencia,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
        auditoria: PortaAuditoria,
    ) -> None:
        super().__init__(uow=uow, relogio=relogio, auditoria=auditoria)
        self._repo_inquerito = repositorio_inquerito
        self._repo_ocorrencia = repositorio_ocorrencia

    async def executar(self, ator: Ator, input_dto: ConcluirInqueritoInput) -> InqueritoOutput:
        return await self._executar_comando(ator, input_dto.inquerito_id, input_dto)

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.GERIR_INQUERITOS, "Apenas o Delegado de Polícia pode concluir inquérito policial.", chave="inquerito.apenas_delegado")

    async def _carregar(self, ator: Ator, entidade_id: UUID) -> Inquerito:
        return await obter_ou_falhar(
            self._repo_inquerito.buscar_por_id,
            entidade_id,
            "Inquérito não encontrado.",
            chave="inquerito.nao_encontrado",
            inquerito_id=str(entidade_id),
        )

    async def _aplicar(self, entidade: Inquerito, ator: Ator, entrada: ConcluirInqueritoInput, agora: datetime) -> None:
        entidade.concluir(entrada.relatorio_final, agora)

    async def _salvar(self, entidade: Inquerito) -> None:
        await self._repo_inquerito.salvar(entidade)

    def _estado_depois(self, entidade: Inquerito, entrada: ConcluirInqueritoInput) -> dict[str, object]:
        return {"numero": entidade.numero, "status": entidade.status.value}

    async def _saida(self, entidade: Inquerito, ator: Ator, agora: datetime) -> InqueritoOutput:
        return para_inquerito_output(entidade, await resumos_vinculados(self._repo_ocorrencia, entidade))
