"""Motor de conexões no domínio: critérios como estratégias e parâmetros como um objeto só."""
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from domain.inquerito.motor_conexoes import (
    CRITERIOS_PADRAO,
    PARAMETROS_MOTOR_PADRAO,
    AreaRiscoReferencia,
    CriterioAreaRisco,
    CriterioConexao,
    CriterioCorrelacaoTemporal,
    CriterioEnvolvidos,
    CriterioItensApreendidos,
    CriterioNatureza,
    CriterioProximidade,
    CriterioTipificacao,
    MotorConexoes,
    ParConexao,
)
from domain.ocorrencia.entity import Envolvido, Ocorrencia, TipoEnvolvido
from domain.shared.geo import Coordenada

AGORA = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)
CENTRO = Coordenada(-29.7845, -55.7912)


def _oc(protocolo: str, natureza: str, nome: str, metros_ao_norte: float = 0.0, horas_atras: float = 2) -> Ocorrencia:
    return Ocorrencia.registrar(
        numero_protocolo=protocolo,
        agente_policial_id=uuid4(),
        natureza=natureza,
        descricao="Descrição dos fatos para apuração formal da ocorrência policial.",
        data_hora_fato=AGORA - timedelta(hours=horas_atras),
        envolvidos=[Envolvido(nome=nome, tipo=TipoEnvolvido.VITIMA)],
        localizacao="Centro",
        coordenada=Coordenada(CENTRO.latitude + metros_ao_norte / 111_195, CENTRO.longitude),
        agora=AGORA,
    )


def test_parametros_padrao_agrupam_pesos_raios_e_janelas() -> None:
    p = PARAMETROS_MOTOR_PADRAO
    assert (p.peso_mesma_natureza, p.peso_natureza_afim, p.peso_mesma_area_risco) == (35, 20, 50)
    assert (p.peso_mesma_placa, p.peso_mesmo_numero_serie, p.peso_tipificacao_comum) == (80, 85, 25)
    assert (p.peso_local_imediato, p.peso_proximidade, p.peso_janela_curta, p.peso_janela_longa) == (25, 15, 25, 15)
    assert p.pontuacao_minima == 40
    assert (p.raio_local_imediato_m, p.raio_proximidade_m, p.raio_padrao_area_risco_m) == (300, 1500, 500)
    assert (p.janela_curta, p.janela_longa) == (timedelta(hours=24), timedelta(hours=72))
    assert (p.limite_candidatas, p.dias_janela_areas_risco) == (150, 30)
    with pytest.raises(FrozenInstanceError):
        p.pontuacao_minima = 0  # type: ignore[misc]


def test_ordem_padrao_dos_criterios_poe_proximidade_e_tempo_por_ultimo() -> None:
    """Proximidade moderada e tempo só pontuam se um critério anterior apurou vínculo substantivo."""
    assert [type(c) for c in CRITERIOS_PADRAO] == [
        CriterioEnvolvidos,
        CriterioNatureza,
        CriterioTipificacao,
        CriterioItensApreendidos,
        CriterioAreaRisco,
        CriterioProximidade,
        CriterioCorrelacaoTemporal,
    ]


def test_pesos_injetados_mudam_a_pontuacao() -> None:
    pivo, cand = _oc("P", "Furto", "Ana Souza"), _oc("C", "Furto", "Bia Lima", metros_ao_norte=100)
    padrao = MotorConexoes().avaliar(pivo, cand)
    pesado = MotorConexoes(replace(PARAMETROS_MOTOR_PADRAO, peso_mesma_natureza=100)).avaliar(pivo, cand)

    assert pesado.pontuacao - padrao.pontuacao == 100 - 35


def test_pontuacao_minima_decide_a_relevancia() -> None:
    pivo, cand = _oc("P", "Furto", "Ana Souza"), _oc("C", "Furto", "Bia Lima", metros_ao_norte=5000, horas_atras=200)

    assert MotorConexoes().avaliar(pivo, cand).relevante is False  # só natureza: 35 < 40
    assert MotorConexoes(replace(PARAMETROS_MOTOR_PADRAO, pontuacao_minima=30)).avaliar(pivo, cand).relevante is True


def test_criterio_novo_entra_sem_alterar_o_motor() -> None:
    class CriterioSempre(CriterioConexao):
        def avaliar(self, par: ParConexao) -> None:
            par.avaliacao.somar(7, "Critério de teste")

    pivo, cand = _oc("P", "Furto", "Ana Souza"), _oc("C", "Dano", "Bia Lima", metros_ao_norte=5000)

    resultado = MotorConexoes(criterios=(CriterioSempre(),)).avaliar(pivo, cand)

    assert (resultado.pontuacao, resultado.motivos) == (7, ("Critério de teste",))


def test_area_de_referencia_conta_pelos_protocolos() -> None:
    pivo, cand = _oc("P", "Dano", "Ana Souza"), _oc("C", "Pichação", "Bia Lima", metros_ao_norte=5000, horas_atras=200)
    area = AreaRiscoReferencia(nome="Zona 1", nivel="CRITICA", centro=None, raio_metros=None, protocolos=frozenset({"P", "C"}))

    resultado = MotorConexoes().avaliar(pivo, cand, (area,))

    assert resultado.motivos == ("Ambas ocorreram na mesma Área de Risco: Zona 1 [Nível CRITICA]",)
    assert resultado.relevante
