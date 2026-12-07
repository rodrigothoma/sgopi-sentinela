"""
Entidade Viatura + máquina de estados (RF02, ETAPA-04 §2).

DISPONIVEL ⇄ INDISPONIVEL (manual) · DISPONIVEL → EM_DESLOCAMENTO (despacho) →
OPERANDO → DISPONIVEL (liberação). Só DISPONIVEL pode ser despachada (UC02 regra 1).
Posição GPS é aceita apenas com timestamp dentro da janela de tolerância (RF02);
posição anterior é mantida se a nova for inválida (RNF04*).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from uuid import UUID, uuid4

from domain.shared.exceptions import ConflitoError, TransicaoInvalidaError, ValorInvalidoError
from domain.shared.geo import Coordenada
from domain.shared.maquina_estados import MaquinaEstados
from domain.shared.validacao import exigir_texto
from domain.shared.versionado import Versionado

LIMITE_PREFIXO = 20
LIMITE_PLACA = 10
LIMITE_RESPONSAVEL = 120


class SituacaoViatura(str, Enum):
    DISPONIVEL = "DISPONIVEL"
    EM_DESLOCAMENTO = "EM_DESLOCAMENTO"
    OPERANDO = "OPERANDO"
    INDISPONIVEL = "INDISPONIVEL"


class SinalViatura(str, Enum):
    """Qualidade do rastreamento GPS exibida no painel tático."""

    OK = "OK"
    SEM_SINAL = "SEM_SINAL"
    SEM_POSICAO = "SEM_POSICAO"


class OperacaoViatura(str, Enum):
    MARCAR_INDISPONIVEL = "marcar_indisponivel"
    MARCAR_DISPONIVEL = "marcar_disponivel"
    DESPACHAR = "despachar"
    CHEGAR_AO_LOCAL = "chegar_ao_local"
    LIBERAR = "liberar"


_D, _I, _E, _O = (
    SituacaoViatura.DISPONIVEL,
    SituacaoViatura.INDISPONIVEL,
    SituacaoViatura.EM_DESLOCAMENTO,
    SituacaoViatura.OPERANDO,
)
MAQUINA_VIATURA: MaquinaEstados[SituacaoViatura, OperacaoViatura] = MaquinaEstados(
    {
        (_D, OperacaoViatura.MARCAR_INDISPONIVEL): _I,  # manual; despachada não pode ser retirada (RF02 aceite 2)
        (_I, OperacaoViatura.MARCAR_DISPONIVEL): _D,
        (_D, OperacaoViatura.DESPACHAR): _E,
        (_E, OperacaoViatura.CHEGAR_AO_LOCAL): _O,
        (_E, OperacaoViatura.LIBERAR): _D,  # fim do atendimento (RF02)
        (_O, OperacaoViatura.LIBERAR): _D,
    }
)


@dataclass(frozen=True)
class Posicao:
    coordenada: Coordenada
    registrada_em: datetime

    def idade(self, agora: datetime) -> timedelta:
        return agora - self.registrada_em


@dataclass
class Viatura(Versionado):
    prefixo: str
    placa: str
    id: UUID = field(default_factory=uuid4)
    situacao: SituacaoViatura = SituacaoViatura.DISPONIVEL
    ultima_posicao: Posicao | None = None
    versao: int = 1
    atualizada_em: datetime | None = None
    responsavel: str | None = None
    ativo: bool = True

    def __post_init__(self) -> None:
        exigir_texto(self.prefixo, "Prefixo da viatura é obrigatório.", chave="viatura.prefixo_vazio")
        exigir_texto(self.placa, "Placa da viatura é obrigatória.", chave="viatura.placa_vazia")
        self.prefixo = self.prefixo.strip().upper()
        self.placa = self.placa.strip().upper().replace(" ", "")
        self.responsavel = (self.responsavel or "").strip() or None
        if len(self.prefixo) > LIMITE_PREFIXO or len(self.placa) > LIMITE_PLACA or len(self.responsavel or "") > LIMITE_RESPONSAVEL:
            raise ValorInvalidoError("Cadastro da viatura excede o tamanho permitido.", chave="viatura.cadastro_longo")

    def alterar_cadastro(self, prefixo: str, placa: str, responsavel: str | None, agora: datetime) -> None:
        """Altera identificação e responsável sem modificar situação ou telemetria."""
        cadastro = Viatura(prefixo=prefixo, placa=placa, responsavel=responsavel)
        self.prefixo, self.placa, self.responsavel = cadastro.prefixo, cadastro.placa, cadastro.responsavel
        self._tocar(agora)

    def excluir(self, agora: datetime) -> None:
        """Retira logicamente da frota, preservando o UUID e os vínculos históricos."""
        if self.situacao not in (SituacaoViatura.DISPONIVEL, SituacaoViatura.INDISPONIVEL):
            raise TransicaoInvalidaError("Viatura em atendimento não pode ser excluída.", chave="viatura.exclusao_em_atendimento")
        self.ativo = False
        self.situacao = SituacaoViatura.INDISPONIVEL
        self._tocar(agora)

    # -------------------------------------------------------------- telemetria
    def registrar_posicao(self, coordenada: Coordenada, registrada_em: datetime, agora: datetime, tolerancia_segundos: int) -> None:
        if registrada_em.tzinfo is None:
            raise ValorInvalidoError("Timestamp da posição sem fuso horário.", chave="telemetria.timestamp_sem_fuso")
        desvio = abs((agora - registrada_em).total_seconds())
        if desvio > tolerancia_segundos:
            raise ValorInvalidoError(
                f"Timestamp da posição fora da janela de {tolerancia_segundos}s (desvio {desvio:.0f}s).",
                chave="telemetria.timestamp_fora_da_janela",
                desvio_segundos=int(desvio),
            )
        if self.ultima_posicao is not None and registrada_em < self.ultima_posicao.registrada_em:
            raise ValorInvalidoError("Posição mais antiga que a última registrada.", chave="telemetria.posicao_retroativa")
        self.ultima_posicao = Posicao(coordenada=coordenada, registrada_em=registrada_em)
        self.atualizada_em = agora

    def posicao_valida(self, agora: datetime, max_idade_segundos: int) -> bool:
        """RNF04*: posição com idade > limite não conta para sugestão automática."""
        return self.ultima_posicao is not None and self.ultima_posicao.idade(agora).total_seconds() <= max_idade_segundos

    def sinal(self, agora: datetime, max_idade_segundos: int) -> str:
        if self.ultima_posicao is None:
            return SinalViatura.SEM_POSICAO
        return SinalViatura.OK if self.posicao_valida(agora, max_idade_segundos) else SinalViatura.SEM_SINAL

    # -------------------------------------------------------------- situação
    def _mudar(self, operacao: OperacaoViatura, agora: datetime) -> None:
        destino = MAQUINA_VIATURA.proximo(self.situacao, operacao)
        if destino is None:
            raise self._transicao_invalida(operacao)
        self.situacao = destino
        self._tocar(agora)

    def _transicao_invalida(self, operacao: OperacaoViatura) -> TransicaoInvalidaError:
        (alvo,) = MAQUINA_VIATURA.destinos(operacao)
        return TransicaoInvalidaError(
            f"Viatura {self.prefixo} em {self.situacao.value} não pode ir para {alvo.value}.",
            chave="viatura.transicao_invalida",
            situacao_atual=self.situacao.value,
            destino=alvo.value,
        )

    def marcar_indisponivel(self, agora: datetime) -> None:
        """Manual, pelo Operador. Viatura despachada não pode ser retirada (RF02 aceite 2)."""
        self._mudar(OperacaoViatura.MARCAR_INDISPONIVEL, agora)

    def marcar_disponivel(self, agora: datetime) -> None:
        self._mudar(OperacaoViatura.MARCAR_DISPONIVEL, agora)

    def despachar(self, agora: datetime) -> None:
        self._mudar(OperacaoViatura.DESPACHAR, agora)

    def chegar_ao_local(self, agora: datetime) -> None:
        """EM_DESLOCAMENTO → OPERANDO, detectada pela telemetria ou confirmada pelo Operador.

        Chegada repetida é conflito, não transição inválida: o estado pedido já vale e
        nada muda (sem nova versão, auditoria ou evento).
        """
        self.exigir_chegada_possivel()
        self._mudar(OperacaoViatura.CHEGAR_AO_LOCAL, agora)

    def exigir_chegada_possivel(self) -> None:
        """Pré-condição de ``chegar_ao_local`` sem mutar: permite validar antes de ler os demais agregados.

        Chegada já registrada é ``ConflitoError``; viatura que não está em deslocamento é
        ``TransicaoInvalidaError`` (mesmas chaves de ``chegar_ao_local``).
        """
        if self.situacao == SituacaoViatura.OPERANDO:
            raise ConflitoError(
                f"Chegada da viatura {self.prefixo} ao local já registrada.", chave="viatura.chegada_ja_registrada"
            )
        if not MAQUINA_VIATURA.permite(self.situacao, OperacaoViatura.CHEGAR_AO_LOCAL):
            raise self._transicao_invalida(OperacaoViatura.CHEGAR_AO_LOCAL)

    def liberar(self, agora: datetime) -> None:
        """Fim do atendimento (RF02): volta a DISPONIVEL."""
        self._mudar(OperacaoViatura.LIBERAR, agora)

    @property
    def despachavel(self) -> bool:
        return self.ativo and self.situacao == SituacaoViatura.DISPONIVEL
