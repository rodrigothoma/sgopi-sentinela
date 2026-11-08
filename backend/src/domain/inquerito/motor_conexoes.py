"""Motor de conexões criminais entre ocorrências (RF06 / UC06 / sq06).

Cada critério é uma estratégia (`CriterioConexao`) que soma pontos e motivos numa `Avaliacao`.
A ordem importa: proximidade moderada e correlação temporal só pontuam quando um critério
anterior já apurou vínculo substantivo (pessoa, causa delituosa ou área de risco em comum),
o que evita sugerir fatos só porque aconteceram perto ou na mesma semana.

Pesos, raios e janelas ficam em `ParametrosMotorConexoes`; as listas de vocabulário
(nomes genéricos, famílias criminais) são regras fixas e ficam como constantes do módulo.
"""
from __future__ import annotations

import re
import unicodedata
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from enum import Enum, auto
from types import MappingProxyType

from domain.ocorrencia.apreensao import ItemApreendido, TipoItemApreendido
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipificacaoPenal, TipoEnvolvido
from domain.shared.documentos import normalizar_cpf
from domain.shared.geo import Coordenada
from domain.shared.tempo import para_utc

PADRAO_PLACA = re.compile(r"\b([A-Z]{3}-?[0-9][0-9A-Z][0-9]{2})\b", re.IGNORECASE)

NOMES_GENERICOS: frozenset[str] = frozenset({
    "desconhecido", "ignorado", "nao identificado", "sem identificacao", "autor desconhecido",
    "vitima", "suspeito", "testemunha", "comunicante", "na", "null", "none", "indigente",
})

class FamiliaCriminal(str, Enum):
    PATRIMONIO_COM_VIOLENCIA = "PATRIMONIO_COM_VIOLENCIA"
    PATRIMONIO_SEM_VIOLENCIA = "PATRIMONIO_SEM_VIOLENCIA"
    CONTRA_A_VIDA = "CONTRA_A_VIDA"
    VIOLENCIA_INTERPESSOAL = "VIOLENCIA_INTERPESSOAL"
    ARMAS_E_DROGAS = "ARMAS_E_DROGAS"


# Termos procurados como substring da natureza normalizada (sem acento, maiúsculas): "ROUBO"
# já cobre "Roubo a Transeunte", "HOMICIDIO" cobre "Tentativa de Homicídio" e assim por diante.
# Latrocínio é roubo seguido de morte (CP art. 157 §3º) e fica no patrimônio com violência.
FAMILIAS_CRIMINAIS: Mapping[FamiliaCriminal, frozenset[str]] = MappingProxyType({
    FamiliaCriminal.PATRIMONIO_COM_VIOLENCIA: frozenset({"ROUBO", "EXTORSAO", "LATROCINIO"}),
    FamiliaCriminal.PATRIMONIO_SEM_VIOLENCIA: frozenset({"FURTO", "ESTELIONATO", "RECEPTACAO", "APROPRIACAO INDEBITA", "FRAUDE"}),
    FamiliaCriminal.CONTRA_A_VIDA: frozenset({"HOMICIDIO", "LESAO CORPORAL"}),
    FamiliaCriminal.VIOLENCIA_INTERPESSOAL: frozenset({
        "VIOLENCIA DOMESTICA", "AMEACA", "PERSEGUICAO", "STALKING", "INJURIA",
        "DESCUMPRIMENTO DE MEDIDA PROTETIVA", "VIOLACAO DE DOMICILIO", "DIFAMACAO", "CALUNIA",
    }),
    FamiliaCriminal.ARMAS_E_DROGAS: frozenset({
        "TRAFICO DE DROGAS", "ASSOCIACAO PARA O TRAFICO", "PORTE ILEGAL DE ARMA", "POSSE ILEGAL DE ARMA", "DISPARO DE ARMA",
    }),
})

# Crime culposo (sem intenção, ex.: acidente de trânsito) não indica atuação criminosa reiterada.
MARCADOR_CULPOSO = "CULPOS"


class CenarioEnvolvido(Enum):
    """Papéis de uma mesma pessoa identificada na ocorrência pivô e na candidata."""

    MESMO_SUSPEITO = auto()
    MESMA_VITIMA = auto()
    CRUZADO = auto()  # suspeito em uma, vítima na outra: possível retaliação ou disputa
    OUTRO_PAPEL = auto()  # testemunha/comunicante


# (peso quando identificado por documento, peso quando identificado só pelo nome)
_PESOS_ENVOLVIDO_PADRAO: Mapping[CenarioEnvolvido, tuple[int, int]] = MappingProxyType({
    CenarioEnvolvido.MESMO_SUSPEITO: (120, 85),
    CenarioEnvolvido.MESMA_VITIMA: (95, 65),
    CenarioEnvolvido.CRUZADO: (110, 80),
    CenarioEnvolvido.OUTRO_PAPEL: (40, 25),
})


@dataclass(frozen=True)
class ParametrosMotorConexoes:
    """Pesos e limiares da pontuação, ajustados em conjunto (maior peso = conexão mais forte)."""

    peso_mesma_natureza: int = 35
    peso_natureza_afim: int = 20
    peso_tipificacao_comum: int = 25
    peso_mesma_placa: int = 80
    peso_mesmo_numero_serie: int = 85
    peso_mesma_area_risco: int = 50
    peso_local_imediato: int = 25
    peso_proximidade: int = 15
    peso_janela_curta: int = 25
    peso_janela_longa: int = 15
    pesos_envolvido: Mapping[CenarioEnvolvido, tuple[int, int]] = field(default=_PESOS_ENVOLVIDO_PADRAO)
    pontuacao_minima: int = 40
    tamanho_minimo_documento: int = 5
    tamanho_minimo_nome: int = 6
    tamanho_minimo_placa: int = 6
    tamanho_minimo_numero_serie: int = 5
    raio_local_imediato_m: int = 300
    raio_proximidade_m: int = 1500
    janela_curta: timedelta = timedelta(hours=24)
    janela_longa: timedelta = timedelta(hours=72)
    limite_candidatas: int = 150
    dias_janela_areas_risco: int = 30


PARAMETROS_MOTOR_PADRAO = ParametrosMotorConexoes()


@dataclass(frozen=True)
class AreaRiscoReferencia:
    """Área de risco vista pelo motor: casa o par pelos protocolos ou, na falta, pelo raio."""

    nome: str
    nivel: str
    centro: Coordenada | None  # None: só casa pelos protocolos
    raio_metros: float
    protocolos: frozenset[str]


class TipoMotivoConexao(str, Enum):
    """Por que duas ocorrências foram ligadas; o frontend traduz pelo tipo e pelos `params`."""

    MESMO_SUSPEITO = "MESMO_SUSPEITO"
    MESMA_VITIMA = "MESMA_VITIMA"
    ENVOLVIDO_CRUZADO = "ENVOLVIDO_CRUZADO"
    MESMA_TESTEMUNHA = "MESMA_TESTEMUNHA"
    MESMA_NATUREZA = "MESMA_NATUREZA"
    NATUREZA_AFIM = "NATUREZA_AFIM"
    TIPIFICACAO_COMUM = "TIPIFICACAO_COMUM"
    MESMA_PLACA = "MESMA_PLACA"
    MESMO_NUMERO_SERIE = "MESMO_NUMERO_SERIE"
    MESMA_AREA_RISCO = "MESMA_AREA_RISCO"
    LOCAL_IMEDIATO = "LOCAL_IMEDIATO"
    PROXIMIDADE = "PROXIMIDADE"
    JANELA_CURTA = "JANELA_CURTA"
    JANELA_LONGA = "JANELA_LONGA"


@dataclass(frozen=True)
class MotivoConexao:
    """Um motivo pontuado: `texto` é a frase em português exibida hoje; `params`, os dados para traduzi-la."""

    tipo: TipoMotivoConexao
    pontos: int
    params: Mapping[str, str | int]
    texto: str


@dataclass
class Avaliacao:
    """Pontuação, motivos e vínculos substantivos acumulados para uma candidata."""

    pontuacao: int = 0
    motivos: list[MotivoConexao] = field(default_factory=list)
    houve_envolvido: bool = False
    mesma_natureza_ou_familia: bool = False
    mesma_area_risco: bool = False

    def somar(self, motivo: MotivoConexao) -> None:
        self.pontuacao += motivo.pontos
        self.motivos.append(motivo)

    @property
    def tem_vinculo_substantivo(self) -> bool:
        """Pessoa, causa delituosa ou área de risco em comum (filtro antirruído)."""
        return self.houve_envolvido or self.mesma_natureza_ou_familia or self.mesma_area_risco


@dataclass(frozen=True)
class ResultadoConexao:
    pontuacao: int
    motivos: tuple[MotivoConexao, ...]
    relevante: bool

    @property
    def textos(self) -> tuple[str, ...]:
        return tuple(m.texto for m in self.motivos)


@dataclass
class ParConexao:
    """O que cada critério enxerga: o par, as áreas de risco, os parâmetros e a avaliação em curso."""

    pivo: Ocorrencia
    candidata: Ocorrencia
    areas_risco: Sequence[AreaRiscoReferencia]
    parametros: ParametrosMotorConexoes
    avaliacao: Avaliacao = field(default_factory=Avaliacao)


class CriterioConexao(ABC):
    @abstractmethod
    def avaliar(self, par: ParConexao) -> None:
        """Soma em `par.avaliacao` os pontos e motivos deste critério (ou nada, se não se aplica)."""


# ---------------------------------------------------------------------------
# Normalização
# ---------------------------------------------------------------------------
def limpar_nome(nome: str | None) -> str:
    """Nome de pessoa em minúsculas, sem acentos, pontuação nem espaços extras."""
    if not nome:
        return ""
    nfkd = unicodedata.normalize("NFKD", nome)
    sem_acento = "".join(c for c in nfkd if not unicodedata.combining(c))
    limpo = re.sub(r"[^\w\s]", "", sem_acento.lower())
    return " ".join(limpo.split())


def familia_criminal(natureza: str) -> FamiliaCriminal | None:
    """Família da natureza pelo termo mais longo contido nela; crimes culposos ficam sem família."""
    normalizada = limpar_nome(natureza).upper()
    if MARCADOR_CULPOSO in normalizada:
        return None
    encontrados = [
        (len(termo), familia) for familia, termos in FAMILIAS_CRIMINAIS.items() for termo in termos if termo in normalizada
    ]
    return max(encontrados, key=lambda t: t[0])[1] if encontrados else None


def pertencem_mesma_familia(natureza_a: str, natureza_b: str) -> bool:
    familia = familia_criminal(natureza_a)
    return familia is not None and familia == familia_criminal(natureza_b)


def _normalizar_identificador(valor: str) -> str:
    """Só letras e dígitos, em maiúsculas (placa, chassi, número de série)."""
    return re.sub(r"[^A-Za-z0-9]", "", valor).upper()


def _artigos(tipificacoes: list[TipificacaoPenal]) -> set[str]:
    return {t.artigo.strip() for t in tipificacoes if t.artigo.strip()}


# ---------------------------------------------------------------------------
# 1. Cruzamento de envolvidos
# ---------------------------------------------------------------------------
def _classificar_cenario(tipo_pivo: TipoEnvolvido, tipo_cand: TipoEnvolvido) -> CenarioEnvolvido:
    if tipo_pivo == tipo_cand == TipoEnvolvido.SUSPEITO:
        return CenarioEnvolvido.MESMO_SUSPEITO
    if tipo_pivo == tipo_cand == TipoEnvolvido.VITIMA:
        return CenarioEnvolvido.MESMA_VITIMA
    if {tipo_pivo, tipo_cand} == {TipoEnvolvido.SUSPEITO, TipoEnvolvido.VITIMA}:
        return CenarioEnvolvido.CRUZADO
    return CenarioEnvolvido.OUTRO_PAPEL


def _motivo_envolvido(
    cenario: CenarioEnvolvido, pontos: int, e_pivo: Envolvido, e_cand: Envolvido, protocolo_cand: str
) -> MotivoConexao:
    nome = (e_pivo.nome or e_cand.nome).strip().title()
    match cenario:
        case CenarioEnvolvido.MESMO_SUSPEITO:
            documento = e_pivo.documento.strip() if e_pivo.documento else ""
            doc = f" (Doc: {documento})" if e_pivo.documento else ""
            return MotivoConexao(
                TipoMotivoConexao.MESMO_SUSPEITO, pontos, {"nome": nome, "documento": documento},
                f"Mesmo suspeito identificado: {nome}{doc}",
            )
        case CenarioEnvolvido.MESMA_VITIMA:
            return MotivoConexao(
                TipoMotivoConexao.MESMA_VITIMA, pontos, {"nome": nome},
                f"Mesma vítima identificada: {nome} (reiteração delituosa contra a mesma parte)",
            )
        case CenarioEnvolvido.CRUZADO:
            params = {"nome": nome, "papel_nesta": e_pivo.tipo.value, "papel_na_outra": e_cand.tipo.value, "protocolo": protocolo_cand}
            return MotivoConexao(
                TipoMotivoConexao.ENVOLVIDO_CRUZADO, pontos, params,
                f"Envolvido cruzado: {nome} é {e_pivo.tipo.value} nesta e foi {e_cand.tipo.value} "
                f"na ocorrência {protocolo_cand} (possível retaliação ou disputa entre partes)",
            )
        case _:
            return MotivoConexao(
                TipoMotivoConexao.MESMA_TESTEMUNHA, pontos, {"nome": nome},
                f"Mesmo comunicante/testemunha em ambos os fatos: {nome}",
            )


class CriterioEnvolvidos(CriterioConexao):
    """Mesma pessoa nas duas ocorrências, por documento (peso maior) ou por nome específico."""

    def avaliar(self, par: ParConexao) -> None:
        pareados: set[tuple[tuple[str, str], tuple[str, str]]] = set()
        for e_pivo in par.pivo.envolvidos:
            chave_pivo = _chave_pessoa(e_pivo)
            for e_cand in par.candidata.envolvidos:
                chave_cand = _chave_pessoa(e_cand)
                if (chave_pivo, chave_cand) in pareados:
                    continue
                por_documento = self._mesmo_documento(chave_pivo[0], chave_cand[0], par.parametros)
                if not (por_documento or self._mesmo_nome(chave_pivo[1], chave_cand[1], par.parametros)):
                    continue
                pareados.add((chave_pivo, chave_cand))
                self._pontuar(par, e_pivo, e_cand, por_documento)

    @staticmethod
    def _mesmo_documento(doc_pivo: str, doc_cand: str, p: ParametrosMotorConexoes) -> bool:
        return bool(doc_pivo) and doc_pivo == doc_cand and len(doc_pivo) >= p.tamanho_minimo_documento

    @staticmethod
    def _mesmo_nome(nome_pivo: str, nome_cand: str, p: ParametrosMotorConexoes) -> bool:
        """Nome só identifica a pessoa se for específico: nem genérico nem curto."""
        return (
            bool(nome_pivo)
            and nome_pivo == nome_cand
            and len(nome_pivo) >= p.tamanho_minimo_nome
            and nome_pivo not in NOMES_GENERICOS
        )

    @staticmethod
    def _pontuar(par: ParConexao, e_pivo: Envolvido, e_cand: Envolvido, por_documento: bool) -> None:
        par.avaliacao.houve_envolvido = True
        cenario = _classificar_cenario(e_pivo.tipo, e_cand.tipo)
        peso_documento, peso_nome = par.parametros.pesos_envolvido[cenario]
        pontos = peso_documento if por_documento else peso_nome
        par.avaliacao.somar(_motivo_envolvido(cenario, pontos, e_pivo, e_cand, par.candidata.numero_protocolo))


def _chave_pessoa(envolvido: Envolvido) -> tuple[str, str]:
    return normalizar_cpf(envolvido.documento or ""), limpar_nome(envolvido.nome)


# ---------------------------------------------------------------------------
# 2. Causa delituosa: natureza, tipificações e itens apreendidos
# ---------------------------------------------------------------------------
class CriterioNatureza(CriterioConexao):
    def avaliar(self, par: ParConexao) -> None:
        pivo, cand, p = par.pivo, par.candidata, par.parametros
        if pivo.natureza.strip().lower() == cand.natureza.strip().lower():
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.MESMA_NATUREZA, p.peso_mesma_natureza, {"natureza": cand.natureza},
                f"Mesma natureza criminal: {cand.natureza}",
            ))
        elif pertencem_mesma_familia(pivo.natureza, cand.natureza):
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.NATUREZA_AFIM, p.peso_natureza_afim,
                {"natureza_pivo": pivo.natureza, "natureza_candidata": cand.natureza},
                f"Naturezas criminais afins: {pivo.natureza} e {cand.natureza}",
            ))
        else:
            return
        par.avaliacao.mesma_natureza_ou_familia = True


class CriterioTipificacao(CriterioConexao):
    def avaliar(self, par: ParConexao) -> None:
        comuns = _artigos(par.pivo.tipificacoes) & _artigos(par.candidata.tipificacoes)
        if comuns:
            par.avaliacao.mesma_natureza_ou_familia = True
            artigos = ", ".join(sorted(comuns))
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.TIPIFICACAO_COMUM, par.parametros.peso_tipificacao_comum, {"artigos": artigos},
                f"Tipificação penal coincidente: {artigos}",
            ))


class CriterioItensApreendidos(CriterioConexao):
    """Mesma placa de veículo ou mesmo número de série (armas, objetos) apreendido nas duas."""

    def avaliar(self, par: ParConexao) -> None:
        p = par.parametros
        placas_pivo, series_pivo = self._placas_e_series(par.pivo.itens_apreendidos, p)
        placas_cand, series_cand = self._placas_e_series(par.candidata.itens_apreendidos, p)
        if placas := ", ".join(sorted(placas_pivo & placas_cand)):
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.MESMA_PLACA, p.peso_mesma_placa, {"placas": placas},
                f"Veículo com mesma placa envolvido: {placas}",
            ))
        if series := ", ".join(sorted(series_pivo & series_cand)):
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.MESMO_NUMERO_SERIE, p.peso_mesmo_numero_serie, {"series": series},
                f"Item/Arma com mesmo número de série: {series}",
            ))

    @staticmethod
    def _placas_e_series(itens: list[ItemApreendido], p: ParametrosMotorConexoes) -> tuple[set[str], set[str]]:
        """O `numero_serie` de um veículo conta só como placa, para não pontuar o mesmo identificador duas vezes."""
        placas: set[str] = set()
        series: set[str] = set()
        for item in itens:
            num_serie = _normalizar_identificador(item.numero_serie or "")
            if item.tipo == TipoItemApreendido.VEICULO:
                if len(num_serie) >= p.tamanho_minimo_placa:
                    placas.add(num_serie)
                placas.update(_normalizar_identificador(m) for m in PADRAO_PLACA.findall(item.descricao or ""))
            elif len(num_serie) >= p.tamanho_minimo_numero_serie:
                series.add(num_serie)
        return placas, series


# ---------------------------------------------------------------------------
# 3. Inteligência territorial: áreas de risco e distância
# ---------------------------------------------------------------------------
class CriterioAreaRisco(CriterioConexao):
    def avaliar(self, par: ParConexao) -> None:
        area = next((a for a in par.areas_risco if self._contem_ambas(a, par)), None)
        if area is None:
            return
        par.avaliacao.mesma_area_risco = True
        par.avaliacao.somar(MotivoConexao(
            TipoMotivoConexao.MESMA_AREA_RISCO, par.parametros.peso_mesma_area_risco,
            {"area": area.nome, "nivel": area.nivel},
            f"Ambas ocorreram na mesma Área de Risco: {area.nome} [Nível {area.nivel}]",
        ))

    @staticmethod
    def _contem_ambas(area: AreaRiscoReferencia, par: ParConexao) -> bool:
        """A área lista os dois protocolos ou, na falta, ambas estão dentro do seu raio."""
        if {par.pivo.numero_protocolo, par.candidata.numero_protocolo} <= area.protocolos:
            return True
        if area.centro is None or not (par.pivo.coordenada and par.candidata.coordenada):
            return False
        return all(oc.coordenada.distancia_metros(area.centro) <= area.raio_metros for oc in (par.pivo, par.candidata))


class CriterioProximidade(CriterioConexao):
    """Local imediato sempre pontua; proximidade moderada só com vínculo substantivo (antirruído)."""

    def avaliar(self, par: ParConexao) -> None:
        pivo, cand, p = par.pivo, par.candidata, par.parametros
        if not (pivo.coordenada and cand.coordenada):
            return
        distancia = pivo.coordenada.distancia_metros(cand.coordenada)
        distancia_m = int(distancia)
        if distancia_m <= p.raio_local_imediato_m:
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.LOCAL_IMEDIATO, p.peso_local_imediato,
                {"distancia_m": distancia_m, "raio_m": p.raio_local_imediato_m},
                f"Local imediato (< {p.raio_local_imediato_m}m de distância: {distancia_m}m)",
            ))
        elif distancia <= p.raio_proximidade_m and par.avaliacao.tem_vinculo_substantivo:
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.PROXIMIDADE, p.peso_proximidade, {"distancia_m": distancia_m},
                f"Proximidade geográfica: {distancia_m}m",
            ))


# ---------------------------------------------------------------------------
# 4. Correlação temporal
# ---------------------------------------------------------------------------
class CriterioCorrelacaoTemporal(CriterioConexao):
    def avaliar(self, par: ParConexao) -> None:
        if not par.avaliacao.tem_vinculo_substantivo:
            return
        p = par.parametros
        delta = abs(para_utc(par.pivo.data_hora_fato) - para_utc(par.candidata.data_hora_fato))
        if delta <= p.janela_curta:
            janela, horas = int(_horas(p.janela_curta)), int(_horas(delta))
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.JANELA_CURTA, p.peso_janela_curta, {"horas": horas, "janela_horas": janela},
                f"Fatos ocorridos no mesmo intervalo de {janela}h ({horas}h de diferença)",
            ))
        elif delta <= p.janela_longa:
            janela = int(_horas(p.janela_longa))
            par.avaliacao.somar(MotivoConexao(
                TipoMotivoConexao.JANELA_LONGA, p.peso_janela_longa, {"dias": delta.days, "janela_horas": janela},
                f"Fatos ocorridos na mesma janela de {janela}h ({delta.days} dias de diferença)",
            ))


def _horas(intervalo: timedelta) -> float:
    return intervalo / timedelta(hours=1)


CRITERIOS_PADRAO: tuple[CriterioConexao, ...] = (
    CriterioEnvolvidos(),
    CriterioNatureza(),
    CriterioTipificacao(),
    CriterioItensApreendidos(),
    CriterioAreaRisco(),
    CriterioProximidade(),
    CriterioCorrelacaoTemporal(),
)


class MotorConexoes:
    """Aplica os critérios em ordem a um par pivô/candidata e decide se a conexão é relevante."""

    def __init__(
        self,
        parametros: ParametrosMotorConexoes = PARAMETROS_MOTOR_PADRAO,
        criterios: Sequence[CriterioConexao] = CRITERIOS_PADRAO,
    ) -> None:
        self.parametros = parametros
        self._criterios = tuple(criterios)

    def avaliar(
        self, pivo: Ocorrencia, candidata: Ocorrencia, areas_risco: Sequence[AreaRiscoReferencia] = ()
    ) -> ResultadoConexao:
        par = ParConexao(pivo, candidata, areas_risco, self.parametros)
        for criterio in self._criterios:
            criterio.avaliar(par)
        av = par.avaliacao
        relevante = av.pontuacao >= self.parametros.pontuacao_minima and av.tem_vinculo_substantivo
        return ResultadoConexao(pontuacao=av.pontuacao, motivos=tuple(av.motivos), relevante=relevante)
