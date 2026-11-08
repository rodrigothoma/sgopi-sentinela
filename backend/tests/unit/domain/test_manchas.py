"""Serviço de domínio das manchas criminais: agrupamento e classificação com parâmetros nomeados."""
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta

import pytest

from domain.inteligencia.manchas import (
    PARAMETROS_AREAS_RISCO_PADRAO,
    NivelRisco,
    ParametrosAreasRisco,
    PontoOcorrencia,
    identificar_areas_risco,
)
from domain.shared.geo import Coordenada

AGORA = datetime(2026, 11, 8, 15, 0, tzinfo=UTC)
CENTRO = Coordenada(-29.7845, -55.7912)


def _ponto(metros_ao_norte: float, horas_atras: float, natureza: str = "Roubo", protocolo: str = "") -> PontoOcorrencia:
    return PontoOcorrencia(
        protocolo=protocolo or f"P-{metros_ao_norte}-{horas_atras}",
        natureza=natureza,
        coordenada=Coordenada(CENTRO.latitude + metros_ao_norte / 111_195, CENTRO.longitude),
        criada_em=AGORA - timedelta(hours=horas_atras),
    )


def test_parametros_padrao_documentam_os_limiares_atuais() -> None:
    p = PARAMETROS_AREAS_RISCO_PADRAO
    assert p.raio_agrupamento_m == 1200.0
    assert (p.minimo_na_janela_curta, p.minimo_no_periodo, p.minimo_critica_na_janela_curta) == (2, 3, 3)
    assert (p.raio_minimo_m, p.raio_maximo_m, p.folga_raio_m) == (350.0, 1500.0, 150.0)
    assert p.janela_curta == timedelta(hours=24)
    assert p.limite_varredura == 500
    assert p.max_naturezas == 3


def test_parametros_sao_imutaveis() -> None:
    with pytest.raises(FrozenInstanceError):
        PARAMETROS_AREAS_RISCO_PADRAO.raio_agrupamento_m = 10.0  # type: ignore[misc]


def test_area_traz_centro_raio_nivel_e_protocolos_na_ordem_do_agrupamento() -> None:
    pontos = [_ponto(0, 1, protocolo="A"), _ponto(100, 2, protocolo="B"), _ponto(200, 3, protocolo="C")]

    [area] = identificar_areas_risco(pontos, AGORA)

    assert area.protocolos == ("A", "B", "C")
    assert area.nivel == NivelRisco.CRITICA
    assert (area.total_ocorrencias, area.total_janela_curta) == (3, 3)
    assert area.centro.latitude == pytest.approx(CENTRO.latitude + 100 / 111_195)
    assert area.raio_metros == 350.0


def test_raio_de_agrupamento_menor_separa_os_pontos() -> None:
    estreito = replace(PARAMETROS_AREAS_RISCO_PADRAO, raio_agrupamento_m=50.0)

    assert identificar_areas_risco([_ponto(0, 1), _ponto(100, 2)], AGORA, estreito) == []


def test_limiar_de_criticidade_configuravel() -> None:
    sensivel = replace(PARAMETROS_AREAS_RISCO_PADRAO, minimo_critica_na_janela_curta=2)

    [area] = identificar_areas_risco([_ponto(0, 1), _ponto(100, 2)], AGORA, sensivel)

    assert area.nivel == NivelRisco.CRITICA


def test_natureza_vazia_conta_como_diversos() -> None:
    [area] = identificar_areas_risco([_ponto(0, 1, natureza=""), _ponto(100, 2, natureza="")], AGORA)

    assert area.naturezas_predominantes == ("Diversos",)


def test_parametros_invalidos_sao_recusados() -> None:
    with pytest.raises(ValueError):
        ParametrosAreasRisco(raio_minimo_m=2000.0, raio_maximo_m=1500.0)


def test_grupo_e_a_posicao_no_agrupamento_inclusive_de_grupos_descartados() -> None:
    isolado = PontoOcorrencia("ISOLADO", "Furto", Coordenada(-29.70, -55.70), AGORA - timedelta(hours=1))

    [area] = identificar_areas_risco([isolado, _ponto(0, 1), _ponto(100, 2)], AGORA)

    assert area.grupo == 2
