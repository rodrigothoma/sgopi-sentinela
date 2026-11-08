"""Casos de uso de frota (RF02): CadastrarViatura, AlterarSituacaoViatura, ListarViaturas."""
from __future__ import annotations

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_gerir_viaturas import (
    AlterarSituacaoInput,
    CadastrarViaturaInput,
    InterfaceAlterarSituacaoViatura,
    InterfaceCadastrarViatura,
    InterfaceListarViaturas,
    ViaturaOutput,
)
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_viatura import RepositorioViatura
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases._comum import carregar_viatura
from application.use_cases.viatura._mapeadores import para_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.shared.exceptions import ConflitoError, ValorInvalidoError
from domain.usuario.permissoes import Permissao
from domain.viatura.entity import SituacaoViatura, Viatura
from domain.viatura.eventos import viatura_situacao_alterada


class CadastrarViatura(InterfaceCadastrarViatura):
    def __init__(self, repositorio: RepositorioViatura, uow: UnidadeDeTrabalho, relogio: Relogio, auditoria: PortaAuditoria, max_idade: int) -> None:
        self._repositorio, self._uow, self._relogio, self._auditoria, self._max_idade = repositorio, uow, relogio, auditoria, max_idade

    async def executar(self, ator: Ator, input_dto: CadastrarViaturaInput) -> ViaturaOutput:
        ator.exigir(Permissao.GERIR_FROTA)
        agora = self._relogio.agora()
        viatura = Viatura(prefixo=input_dto.prefixo, placa=input_dto.placa, atualizada_em=agora)
        async with self._uow:
            if await self._repositorio.buscar_por_prefixo(viatura.prefixo):
                raise ConflitoError(f"Prefixo {viatura.prefixo} já cadastrado.", chave="viatura.prefixo_duplicado")
            if await self._repositorio.buscar_por_placa(viatura.placa):
                raise ConflitoError(f"Placa {viatura.placa} já cadastrada.", chave="viatura.placa_duplicada")
            await self._repositorio.salvar(viatura)
            await self._auditoria.registrar(
                RegistroAuditoria(quem=ator.id, quando=agora, operacao=OperacaoAuditada.VIATURA_CADASTRAR, entidade=EntidadeAuditada.VIATURA, entidade_id=str(viatura.id), dados_depois={"prefixo": viatura.prefixo, "placa": viatura.placa}, ip=ator.ip)
            )
            await self._uow.commit()
        return para_output(viatura, agora, self._max_idade)


class AlterarSituacaoViatura(InterfaceAlterarSituacaoViatura):
    def __init__(self, repositorio: RepositorioViatura, uow: UnidadeDeTrabalho, relogio: Relogio, auditoria: PortaAuditoria, publicador: PublicadorEventos, max_idade: int) -> None:
        self._repositorio, self._uow, self._relogio, self._auditoria, self._publicador, self._max_idade = repositorio, uow, relogio, auditoria, publicador, max_idade

    async def executar(self, ator: Ator, input_dto: AlterarSituacaoInput) -> ViaturaOutput:
        ator.exigir(Permissao.GERIR_FROTA)
        agora = self._relogio.agora()
        if input_dto.situacao not in (SituacaoViatura.DISPONIVEL.value, SituacaoViatura.INDISPONIVEL.value):
            raise ValorInvalidoError("Só DISPONIVEL/INDISPONIVEL podem ser definidas manualmente.", chave="viatura.situacao_manual_invalida")
        async with self._uow:
            viatura = await carregar_viatura(self._repositorio, input_dto.viatura_id)
            antes = viatura.situacao.value
            if input_dto.situacao == SituacaoViatura.INDISPONIVEL.value:
                viatura.marcar_indisponivel(agora)
            else:
                viatura.marcar_disponivel(agora)
            await self._repositorio.salvar(viatura)
            await self._auditoria.registrar(
                RegistroAuditoria(quem=ator.id, quando=agora, operacao=OperacaoAuditada.VIATURA_ALTERAR_SITUACAO, entidade=EntidadeAuditada.VIATURA, entidade_id=str(viatura.id), dados_antes={"situacao": antes}, dados_depois={"situacao": viatura.situacao.value}, ip=ator.ip)
            )
            await self._uow.commit()
        await self._publicador.publicar(viatura_situacao_alterada(viatura, agora))
        return para_output(viatura, agora, self._max_idade)


class ListarViaturas(InterfaceListarViaturas):
    def __init__(self, repositorio: RepositorioViatura, relogio: Relogio, max_idade: int) -> None:
        self._repositorio, self._relogio, self._max_idade = repositorio, relogio, max_idade

    async def executar(self, ator: Ator) -> tuple[ViaturaOutput, ...]:
        ator.exigir(Permissao.CONSULTAR_FROTA)
        agora = self._relogio.agora()
        return tuple(para_output(v, agora, self._max_idade) for v in await self._repositorio.listar())
