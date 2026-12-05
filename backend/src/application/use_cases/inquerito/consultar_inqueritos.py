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
from application.use_cases.inquerito._comum import carregar_inquerito, resumos_das_ocorrencias
from application.use_cases.inquerito._mapeadores import para_inquerito_output
from domain.auditoria.evento import EventoAuditoria
from domain.inquerito.auditoria import InqueritoConcluido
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

        outputs = [para_inquerito_output(inq, await resumos_das_ocorrencias(self._repo_ocorrencia, inq)) for inq in inqueritos]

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

        inquerito = await carregar_inquerito(self._repo_inquerito, inquerito_id)

        return para_inquerito_output(inquerito, await resumos_das_ocorrencias(self._repo_ocorrencia, inquerito))


class ConcluirInquerito(ComandoAuditado[Inquerito, ConcluirInqueritoInput, InqueritoOutput], InterfaceConcluirInquerito):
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

    def _autorizar(self, ator: Ator) -> None:
        ator.exigir(Permissao.GERIR_INQUERITOS, "Apenas o Delegado de Polícia pode concluir inquérito policial.", chave="inquerito.apenas_delegado")

    async def _carregar(self, ator: Ator, dados: ConcluirInqueritoInput) -> Inquerito:
        return await carregar_inquerito(self._repo_inquerito, dados.inquerito_id)

    async def _aplicar(self, entidade: Inquerito, ator: Ator, dados: ConcluirInqueritoInput, agora: datetime) -> EventoAuditoria:
        entidade.concluir(dados.relatorio_final, agora)
        return InqueritoConcluido.de(entidade)

    async def _salvar(self, entidade: Inquerito) -> None:
        await self._repo_inquerito.salvar(entidade)

    async def _saida(self, entidade: Inquerito, ator: Ator, agora: datetime) -> InqueritoOutput:
        return para_inquerito_output(entidade, await resumos_das_ocorrencias(self._repo_ocorrencia, entidade))
