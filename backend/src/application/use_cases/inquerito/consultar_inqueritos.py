"""Casos de uso para consulta e conclusão de Inquéritos Policiais (RF06 / UC06)."""
from __future__ import annotations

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
from application.use_cases._comum import obter_ou_falhar
from application.use_cases.inquerito._comum import resumos_vinculados
from application.use_cases.inquerito._mapeadores import para_inquerito_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.inquerito.entity import StatusInquerito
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


class ConcluirInquerito(InterfaceConcluirInquerito):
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

    async def executar(self, ator: Ator, input_dto: ConcluirInqueritoInput) -> InqueritoOutput:
        ator.exigir(Permissao.GERIR_INQUERITOS, "Apenas o Delegado de Polícia pode concluir inquérito policial.", chave="inquerito.apenas_delegado")

        inquerito = await obter_ou_falhar(
            self._repo_inquerito.buscar_por_id,
            input_dto.inquerito_id,
            "Inquérito não encontrado.",
            chave="inquerito.nao_encontrado",
            inquerito_id=str(input_dto.inquerito_id),
        )

        agora = self._relogio.agora()
        inquerito.concluir(input_dto.relatorio_final, agora)

        async with self._uow:
            await self._repo_inquerito.salvar(inquerito)
            await self._auditoria.registrar(
                RegistroAuditoria(
                    quem=ator.id,
                    quando=agora,
                    operacao=OperacaoAuditada.INQUERITO_CONCLUIR,
                    entidade=EntidadeAuditada.INQUERITO,
                    entidade_id=str(inquerito.id),
                    dados_depois={"numero": inquerito.numero, "status": inquerito.status.value},
                    ip=ator.ip,
                )
            )
            await self._uow.commit()

        resumos = await resumos_vinculados(self._repo_ocorrencia, inquerito)

        return para_inquerito_output(inquerito, resumos)
