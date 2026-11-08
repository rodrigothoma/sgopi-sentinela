"""Casos de uso da Comunicação Interagências (RF10 / UC10): enviar, consultar e responder ofícios.

O número do ofício é reservado dentro da mesma transação que grava o ofício, as notificações e a
auditoria: se algo falhar, nada é confirmado e a numeração não salta.
"""
from __future__ import annotations

from datetime import datetime

from application.ports.inbound.ator import Ator
from application.ports.inbound.interface_comunicacoes_interagencias import (
    ComunicacaoInteragenciasOutput,
    EnviarComunicacaoInput,
    InterfaceConsultarComunicacoesInteragencias,
    InterfaceEnviarComunicacaoInteragencias,
    InterfaceResponderComunicacaoInteragencias,
    ResponderComunicacaoInput,
)
from application.ports.outbound.gerador_numero_sequencial import GeradorNumeroSequencial
from application.ports.outbound.porta_auditoria import PortaAuditoria
from application.ports.outbound.publicador_eventos import PublicadorEventos
from application.ports.outbound.relogio import Relogio
from application.ports.outbound.repositorio_comunicacao_interagencias import RepositorioComunicacaoInteragencias
from application.ports.outbound.repositorio_notificacao import RepositorioNotificacao
from application.ports.outbound.repositorio_ocorrencia import RepositorioOcorrencia
from application.ports.outbound.unidade_de_trabalho import UnidadeDeTrabalho
from application.use_cases.interagencias._mapeadores import para_comunicacao_output
from domain.auditoria.catalogo import EntidadeAuditada, OperacaoAuditada
from domain.auditoria.entity import RegistroAuditoria
from domain.interagencias.entity import (
    PAPEIS_POR_NIVEL_SIGILO,
    ComunicacaoInteragencias,
    PrioridadeComunicacao,
    niveis_sigilo_visiveis,
)
from domain.notificacao.entity import Notificacao, PrioridadeNotificacao, TipoNotificacao
from domain.shared.eventos import EventoDominio
from domain.shared.exceptions import EntidadeNaoEncontradaError
from domain.shared.numeracao import TipoNumeracao
from domain.usuario.permissoes import Permissao

EVENTO_OFICIO_CRIADO = "COMUNICACAO_INTERAGENCIAS_CRIADA"
PREFIXO_RESPOSTA = "Re: "
ROTA_INTERAGENCIAS = "/interagencias"


def _notificacoes_de_envio(oficio: ComunicacaoInteragencias, instante: datetime) -> list[Notificacao]:
    """Uma notificação por departamento destinatário; ofício restrito notifica só os papéis que podem lê-lo.

    Sem papel de destino a notificação é difundida a todos (usuários não têm departamento),
    então ofícios RESERVADO/CONFIDENCIAL recebem uma notificação por papel autorizado.
    """
    papeis = PAPEIS_POR_NIVEL_SIGILO.get(oficio.nivel_sigilo)
    alvos: list[str | None] = [None] if papeis is None else sorted(p.value for p in papeis)
    urgente = oficio.prioridade in (PrioridadeComunicacao.ALTA, PrioridadeComunicacao.URGENTE)
    return [
        Notificacao.criar(
            titulo=f"Novo Ofício Interagências: {oficio.numero_oficio}",
            mensagem=f"Ofício recebido de {oficio.departamento_origem}: '{oficio.assunto}'",
            tipo=TipoNotificacao.COMUNICACAO_INTERAGENCIAS,
            prioridade=PrioridadeNotificacao.ALTA if urgente else PrioridadeNotificacao.MEDIA,
            departamento_destinatario=departamento,
            papel_destinatario=papel,
            link=f"{ROTA_INTERAGENCIAS}?oficio={oficio.numero_oficio}",
            metadados={
                "comunicacao_id": str(oficio.id),
                "numero_oficio": oficio.numero_oficio,
                "departamento_origem": oficio.departamento_origem,
                "nivel_sigilo": oficio.nivel_sigilo.value,
            },
            instante=instante,
        )
        for departamento in oficio.departamentos_destinatarios
        for papel in alvos
    ]


def _evento_oficio_criado(oficio: ComunicacaoInteragencias, instante: datetime) -> EventoDominio:
    return EventoDominio(
        tipo=EVENTO_OFICIO_CRIADO,
        ocorrido_em=instante,
        dados={
            "id": str(oficio.id),
            "numero_oficio": oficio.numero_oficio,
            "origem": oficio.departamento_origem,
            "destinatarios": oficio.departamentos_destinatarios,
            "assunto": oficio.assunto,
            "nivel_sigilo": oficio.nivel_sigilo.value,
            "remetente_id": str(oficio.remetente_id),
        },
    )


class EnviarComunicacaoInteragencias(InterfaceEnviarComunicacaoInteragencias):
    def __init__(
        self,
        repositorio_comunicacao: RepositorioComunicacaoInteragencias,
        gerador_oficio: GeradorNumeroSequencial,
        repositorio_ocorrencia: RepositorioOcorrencia,
        repositorio_notificacao: RepositorioNotificacao,
        porta_auditoria: PortaAuditoria,
        publicador_eventos: PublicadorEventos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo = repositorio_comunicacao
        self._gerador = gerador_oficio
        self._repo_ocorrencia = repositorio_ocorrencia
        self._repo_notif = repositorio_notificacao
        self._porta_auditoria = porta_auditoria
        self._publicador = publicador_eventos
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator, input_dto: EnviarComunicacaoInput) -> ComunicacaoInteragenciasOutput:
        ator.exigir(Permissao.ENVIAR_OFICIO)
        await self._exigir_protocolo_existente(input_dto.protocolo_ocorrencia)
        agora = self._relogio.agora()
        async with self._uow:
            oficio = await self._repo.salvar(await self._criar(ator, input_dto, agora))
            for notificacao in _notificacoes_de_envio(oficio, agora):
                await self._repo_notif.salvar(notificacao)
            await self._porta_auditoria.registrar(self._auditoria(ator, oficio, agora))
            await self._uow.commit()
        await self._publicador.publicar(_evento_oficio_criado(oficio, agora))
        return para_comunicacao_output(oficio)

    async def _exigir_protocolo_existente(self, protocolo: str | None) -> None:
        if not (protocolo and protocolo.strip()):
            return
        if await self._repo_ocorrencia.buscar_por_protocolo(protocolo.strip()) is None:
            raise EntidadeNaoEncontradaError(
                f"Ocorrência de protocolo '{protocolo.strip()}' não foi localizada.",
                chave="interagencias.protocolo_nao_encontrado",
                protocolo=protocolo.strip(),
            )

    async def _criar(self, ator: Ator, entrada: EnviarComunicacaoInput, agora: datetime) -> ComunicacaoInteragencias:
        return ComunicacaoInteragencias.criar(
            numero_oficio=await self._gerador.proximo(TipoNumeracao.OFICIO, agora.year),
            departamento_origem=entrada.departamento_origem,
            departamentos_destinatarios=entrada.departamentos_destinatarios,
            remetente_id=ator.id,
            assunto=entrada.assunto,
            corpo=entrada.corpo,
            protocolo_ocorrencia=entrada.protocolo_ocorrencia,
            nivel_sigilo=entrada.nivel_sigilo,
            prioridade=entrada.prioridade,
            instante=agora,
        )

    @staticmethod
    def _auditoria(ator: Ator, oficio: ComunicacaoInteragencias, agora: datetime) -> RegistroAuditoria:
        return RegistroAuditoria(
            quem=ator.id,
            quando=agora,
            operacao=OperacaoAuditada.INTERAGENCIAS_ENVIAR,
            entidade=EntidadeAuditada.COMUNICACAO_INTERAGENCIAS,
            entidade_id=str(oficio.id),
            dados_depois={
                "numero_oficio": oficio.numero_oficio,
                "origem": oficio.departamento_origem,
                "destinatarios": oficio.departamentos_destinatarios,
                "assunto": oficio.assunto,
                "protocolo": oficio.protocolo_ocorrencia,
            },
            ip=ator.ip,
        )


class ConsultarComunicacoesInteragencias(InterfaceConsultarComunicacoesInteragencias):
    def __init__(self, repositorio: RepositorioComunicacaoInteragencias) -> None:
        self._repo = repositorio

    async def executar(
        self,
        ator: Ator,
        departamento: str | None = None,
        protocolo: str | None = None,
    ) -> list[ComunicacaoInteragenciasOutput]:
        """Lista apenas os ofícios que o ator pode ler pelo nível de sigilo (ou que ele enviou)."""
        oficios = await self._repo.listar(
            departamento=departamento,
            protocolo=protocolo,
            niveis_sigilo=niveis_sigilo_visiveis(ator.papel),
            visivel_ao_usuario=ator.id,
        )
        return [para_comunicacao_output(o) for o in oficios]


class ResponderComunicacaoInteragencias(InterfaceResponderComunicacaoInteragencias):
    def __init__(
        self,
        repositorio_comunicacao: RepositorioComunicacaoInteragencias,
        gerador_oficio: GeradorNumeroSequencial,
        repositorio_notificacao: RepositorioNotificacao,
        porta_auditoria: PortaAuditoria,
        publicador_eventos: PublicadorEventos,
        relogio: Relogio,
        uow: UnidadeDeTrabalho,
    ) -> None:
        self._repo = repositorio_comunicacao
        self._gerador = gerador_oficio
        self._repo_notif = repositorio_notificacao
        self._porta_auditoria = porta_auditoria
        self._publicador = publicador_eventos
        self._relogio = relogio
        self._uow = uow

    async def executar(self, ator: Ator, input_dto: ResponderComunicacaoInput) -> ComunicacaoInteragenciasOutput:
        ator.exigir(Permissao.ENVIAR_OFICIO)
        pai = await self._original_visivel(ator, input_dto)
        agora = self._relogio.agora()
        async with self._uow:
            resposta = await self._repo.salvar(await self._criar(ator, pai, input_dto, agora))
            await self._repo_notif.salvar(_notificacao_de_resposta(resposta, pai, agora))
            await self._porta_auditoria.registrar(self._auditoria(ator, resposta, agora))
            await self._uow.commit()
        return para_comunicacao_output(resposta)

    async def _original_visivel(self, ator: Ator, entrada: ResponderComunicacaoInput) -> ComunicacaoInteragencias:
        """Ofício que o ator não pode ler responde como inexistente (não revela que existe)."""
        pai = await self._repo.buscar_por_id(entrada.mensagem_pai_id)
        if pai is None or not pai.visivel_para(ator.papel, ator.id):
            raise EntidadeNaoEncontradaError(
                "Comunicação original não encontrada.",
                chave="interagencias.nao_encontrada",
                comunicacao_id=str(entrada.mensagem_pai_id),
            )
        return pai

    async def _criar(
        self, ator: Ator, pai: ComunicacaoInteragencias, entrada: ResponderComunicacaoInput, agora: datetime
    ) -> ComunicacaoInteragencias:
        assunto = entrada.assunto if entrada.assunto.startswith(PREFIXO_RESPOSTA) else f"{PREFIXO_RESPOSTA}{entrada.assunto}"
        return ComunicacaoInteragencias.criar(
            numero_oficio=await self._gerador.proximo(TipoNumeracao.OFICIO, agora.year),
            departamento_origem=entrada.departamento_origem,
            departamentos_destinatarios=[pai.departamento_origem],
            remetente_id=ator.id,
            assunto=assunto,
            corpo=entrada.corpo,
            protocolo_ocorrencia=pai.protocolo_ocorrencia,
            nivel_sigilo=pai.nivel_sigilo,
            prioridade=entrada.prioridade,
            mensagem_pai_id=pai.id,
            instante=agora,
        )

    @staticmethod
    def _auditoria(ator: Ator, resposta: ComunicacaoInteragencias, agora: datetime) -> RegistroAuditoria:
        return RegistroAuditoria(
            quem=ator.id,
            quando=agora,
            operacao=OperacaoAuditada.INTERAGENCIAS_RESPONDER,
            entidade=EntidadeAuditada.COMUNICACAO_INTERAGENCIAS,
            entidade_id=str(resposta.id),
            dados_depois={"mensagem_pai_id": str(resposta.mensagem_pai_id), "numero_oficio": resposta.numero_oficio},
            ip=ator.ip,
        )


def _notificacao_de_resposta(
    resposta: ComunicacaoInteragencias, pai: ComunicacaoInteragencias, agora: datetime
) -> Notificacao:
    return Notificacao.criar(
        titulo=f"Resposta a Ofício: {resposta.numero_oficio}",
        mensagem=f"Resposta recebida de {resposta.departamento_origem} ref. '{pai.numero_oficio}'",
        tipo=TipoNotificacao.COMUNICACAO_INTERAGENCIAS,
        usuario_id=pai.remetente_id,
        departamento_destinatario=pai.departamento_origem,
        link=f"{ROTA_INTERAGENCIAS}?oficio={pai.numero_oficio}",
        instante=agora,
    )
