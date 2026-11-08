"""Manchas criminais (RF05 / UC05): agrupa ocorrências próximas e classifica as áreas de risco.

O agrupamento é guloso: cada ocorrência ainda livre vira semente e absorve as livres a até
`raio_agrupamento_m` dela (não do centro do grupo). O custo é quadrático no número de pontos,
limitado por `limite_varredura` na leitura feita pelo caso de uso.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from domain.shared.geo import Coordenada

NATUREZA_SEM_DESCRICAO = "Diversos"


class NivelRisco(str, Enum):
    ALTA = "ALTA"
    CRITICA = "CRITICA"


@dataclass(frozen=True)
class ParametrosAreasRisco:
    """Limiares da heurística de manchas, ajustados em conjunto (ver `AGENTS.md` §4, constantes).

    Uma área existe com `minimo_na_janela_curta` ocorrências na janela curta OU `minimo_no_periodo`
    no período consultado; vira CRÍTICA com `minimo_critica_na_janela_curta` na janela curta.
    O raio desenhado é a maior distância ao centro mais a folga, entre o mínimo e o máximo.
    """

    raio_agrupamento_m: float = 1200.0
    janela_curta: timedelta = timedelta(hours=24)
    minimo_na_janela_curta: int = 2
    minimo_no_periodo: int = 3
    minimo_critica_na_janela_curta: int = 3
    raio_minimo_m: float = 350.0
    raio_maximo_m: float = 1500.0
    folga_raio_m: float = 150.0
    limite_varredura: int = 500
    max_naturezas: int = 3

    def __post_init__(self) -> None:
        if not 0 < self.raio_minimo_m <= self.raio_maximo_m:
            raise ValueError("Faixa de raio inválida: exige 0 < raio_minimo_m <= raio_maximo_m.")
        if self.raio_agrupamento_m <= 0 or self.limite_varredura <= 0 or self.max_naturezas <= 0:
            raise ValueError("Raio de agrupamento, limite de varredura e máximo de naturezas devem ser positivos.")


PARAMETROS_AREAS_RISCO_PADRAO = ParametrosAreasRisco()


@dataclass(frozen=True)
class PontoOcorrencia:
    """O que a mancha precisa saber de uma ocorrência georreferenciada."""

    protocolo: str
    natureza: str
    coordenada: Coordenada
    criada_em: datetime


@dataclass(frozen=True)
class AreaRisco:
    """`grupo` é a posição (1..n) do grupo no agrupamento, contando os que não atingiram os limiares."""

    grupo: int
    centro: Coordenada
    raio_metros: float
    nivel: NivelRisco
    total_ocorrencias: int
    total_janela_curta: int
    naturezas_predominantes: tuple[str, ...]
    protocolos: tuple[str, ...]


def identificar_areas_risco(
    pontos: list[PontoOcorrencia], agora: datetime, parametros: ParametrosAreasRisco = PARAMETROS_AREAS_RISCO_PADRAO
) -> list[AreaRisco]:
    """Áreas que atingem os limiares, na ordem em que os grupos foram formados."""
    inicio_janela_curta = agora - parametros.janela_curta
    areas = []
    for posicao, grupo in enumerate(_agrupar(pontos, parametros.raio_agrupamento_m), start=1):
        na_janela_curta = sum(1 for p in grupo if p.criada_em >= inicio_janela_curta)
        if na_janela_curta >= parametros.minimo_na_janela_curta or len(grupo) >= parametros.minimo_no_periodo:
            areas.append(_montar_area(posicao, grupo, na_janela_curta, parametros))
    return areas


def _agrupar(pontos: list[PontoOcorrencia], raio_m: float) -> list[list[PontoOcorrencia]]:
    livres = list(range(len(pontos)))
    grupos = []
    while livres:
        semente = pontos[livres.pop(0)]
        vizinhos = [i for i in livres if semente.coordenada.distancia_metros(pontos[i].coordenada) <= raio_m]
        livres = [i for i in livres if i not in set(vizinhos)]
        grupos.append([semente, *(pontos[i] for i in vizinhos)])
    return grupos


def _montar_area(
    posicao: int, grupo: list[PontoOcorrencia], na_janela_curta: int, parametros: ParametrosAreasRisco
) -> AreaRisco:
    centro = Coordenada(
        sum(p.coordenada.latitude for p in grupo) / len(grupo),
        sum(p.coordenada.longitude for p in grupo) / len(grupo),
    )
    maior_distancia = max(centro.distancia_metros(p.coordenada) for p in grupo)
    raio = max(parametros.raio_minimo_m, min(parametros.raio_maximo_m, maior_distancia + parametros.folga_raio_m))
    critica = na_janela_curta >= parametros.minimo_critica_na_janela_curta
    return AreaRisco(
        grupo=posicao,
        centro=centro,
        raio_metros=raio,
        nivel=NivelRisco.CRITICA if critica else NivelRisco.ALTA,
        total_ocorrencias=len(grupo),
        total_janela_curta=na_janela_curta,
        naturezas_predominantes=_naturezas_predominantes(grupo, parametros.max_naturezas),
        protocolos=tuple(p.protocolo for p in grupo),
    )


def _naturezas_predominantes(grupo: list[PontoOcorrencia], maximo: int) -> tuple[str, ...]:
    """Mais frequentes primeiro; no empate, vale a ordem de aparição no grupo (sort estável)."""
    contagem = Counter(p.natureza or NATUREZA_SEM_DESCRICAO for p in grupo)
    return tuple(sorted(contagem, key=lambda n: contagem[n], reverse=True)[:maximo])
