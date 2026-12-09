"""Portas de entrada: gestão de frota e telemetria (RF02)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from application.ports.inbound.ator import Ator


@dataclass(frozen=True)
class CadastrarViaturaInput:
    prefixo: str
    placa: str
    responsavel: str | None = None


@dataclass(frozen=True)
class AlterarSituacaoInput:
    viatura_id: UUID
    situacao: str  # DISPONIVEL | INDISPONIVEL (manual)


@dataclass(frozen=True)
class ViaturaOutput:
    id: UUID
    prefixo: str
    placa: str
    situacao: str
    latitude: float | None
    longitude: float | None
    posicao_registrada_em: str | None
    sinal: str  # OK | SEM_SINAL | SEM_POSICAO
    versao: int
    responsavel: str | None = None
    ativo: bool = True


@dataclass(frozen=True)
class RegistrarPosicaoInput:
    viatura_id: UUID
    latitude: float
    longitude: float
    registrada_em: datetime
    origem: str = "http"
    # Quem enviou a posição quando não é o rastreador (operador humano em ambiente não produtivo)
    por_id: UUID | None = None


class InterfaceCadastrarViatura(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, input_dto: CadastrarViaturaInput) -> ViaturaOutput: ...


class InterfaceAlterarSituacaoViatura(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, input_dto: AlterarSituacaoInput) -> ViaturaOutput: ...


class InterfaceListarViaturas(ABC):
    @abstractmethod
    async def executar(self, ator: Ator) -> tuple[ViaturaOutput, ...]: ...


class InterfaceRegistrarPosicaoViatura(ABC):
    @abstractmethod
    async def executar(self, input_dto: RegistrarPosicaoInput) -> ViaturaOutput: ...


@dataclass(frozen=True)
class ConfirmarChegadaInput:
    viatura_id: UUID


class InterfaceConfirmarChegadaViatura(ABC):
    """Chegada ao local confirmada pelo Operador quando a telemetria não a detecta (UC02, exceção de GPS)."""

    @abstractmethod
    async def executar(self, ator: Ator, input_dto: ConfirmarChegadaInput) -> ViaturaOutput: ...


class InterfaceEmitirCredencialTelemetria(ABC):
    @abstractmethod
    async def executar(self, ator: Ator, viatura_id: UUID) -> str:
        """Credencial do rastreador da viatura (ato auditado)."""


@dataclass(frozen=True)
class EditarViaturaInput:
    """Cadastro completo com a versão que o operador visualizou antes de editar."""

    viatura_id: UUID
    prefixo: str
    placa: str
    responsavel: str | None
    versao: int


@dataclass(frozen=True)
class ExcluirViaturaInput:
    """Exclusão lógica condicionada à versão exibida na frota."""

    viatura_id: UUID
    versao: int


class InterfaceEditarViatura(ABC):
    """Edita apenas a identificação e o responsável, preservando os dados operacionais."""

    @abstractmethod
    async def executar(self, ator: Ator, input_dto: EditarViaturaInput) -> ViaturaOutput: ...


class InterfaceExcluirViatura(ABC):
    """Retira o cadastro da frota ativa sem apagar seu histórico."""

    @abstractmethod
    async def executar(self, ator: Ator, input_dto: ExcluirViaturaInput) -> None: ...


@dataclass(frozen=True)
class OrdemAtivaViaturaOutput:
    """Destino da ordem de despacho ativa de uma viatura, entregue ao terminal embarcado (UC02)."""

    ordem_id: UUID
    numero_ordem: str
    ocorrencia_id: UUID
    numero_protocolo: str
    natureza: str
    localizacao: str
    latitude: float
    longitude: float
    prioridade: str
    observacoes: str | None
    apoio: bool
    criada_em: str


class InterfaceConsultarOrdemAtivaViatura(ABC):
    """Retorna a ordem de serviço ativa da viatura com o destino da ocorrência, ou None."""

    @abstractmethod
    async def executar(self, viatura_id: UUID) -> OrdemAtivaViaturaOutput | None: ...
