"""Motor de conexões no domínio: critérios como estratégias e parâmetros como um objeto só."""
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from domain.inquerito.motor_conexoes import (
    CRITERIOS_PADRAO,
    FAMILIAS_CRIMINAIS,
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
    FamiliaCriminal,
    MotivoConexao,
    MotorConexoes,
    ParConexao,
    TipoMotivoConexao,
    familia_criminal,
    pertencem_mesma_familia,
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
    assert (p.raio_local_imediato_m, p.raio_proximidade_m) == (300, 1500)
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
            par.avaliacao.somar(MotivoConexao(TipoMotivoConexao.MESMA_NATUREZA, 7, {}, "Critério de teste"))

    pivo, cand = _oc("P", "Furto", "Ana Souza"), _oc("C", "Dano", "Bia Lima", metros_ao_norte=5000)

    resultado = MotorConexoes(criterios=(CriterioSempre(),)).avaliar(pivo, cand)

    assert (resultado.pontuacao, resultado.textos) == (7, ("Critério de teste",))


def test_area_de_referencia_conta_pelos_protocolos() -> None:
    pivo, cand = _oc("P", "Dano", "Ana Souza"), _oc("C", "Pichação", "Bia Lima", metros_ao_norte=5000, horas_atras=200)
    area = AreaRiscoReferencia(nome="Zona 1", nivel="CRITICA", centro=None, raio_metros=500.0, protocolos=frozenset({"P", "C"}))

    resultado = MotorConexoes().avaliar(pivo, cand, (area,))

    assert resultado.textos == ("Ambas ocorreram na mesma Área de Risco: Zona 1 [Nível CRITICA]",)
    assert resultado.relevante


def test_motivos_estruturados_trazem_tipo_pontos_parametros_e_texto() -> None:
    pivo = _oc("P", "Roubo a Transeunte", "Ana Souza")
    cand = _oc("C", "Extorsão", "Bia Lima", metros_ao_norte=800, horas_atras=50)

    resultado = MotorConexoes().avaliar(pivo, cand)

    assert [(m.tipo, m.pontos) for m in resultado.motivos] == [
        (TipoMotivoConexao.NATUREZA_AFIM, 20),
        (TipoMotivoConexao.PROXIMIDADE, 15),
        (TipoMotivoConexao.JANELA_LONGA, 15),
    ]
    afim, proximidade, janela = resultado.motivos
    assert dict(afim.params) == {"natureza_pivo": "Roubo a Transeunte", "natureza_candidata": "Extorsão"}
    assert dict(proximidade.params) == {"distancia_m": 800}
    assert dict(janela.params) == {"dias": 2, "janela_horas": 72}
    assert resultado.textos == (
        "Naturezas criminais afins: Roubo a Transeunte e Extorsão",
        "Proximidade geográfica: 800m",
        "Fatos ocorridos na mesma janela de 72h (2 dias de diferença)",
    )


@pytest.mark.parametrize(
    ("natureza", "familia"),
    [
        ("Roubo a Transeunte", FamiliaCriminal.PATRIMONIO_COM_VIOLENCIA),
        ("Tentativa de Latrocínio", FamiliaCriminal.PATRIMONIO_COM_VIOLENCIA),
        ("Furto Qualificado", FamiliaCriminal.PATRIMONIO_SEM_VIOLENCIA),
        ("Tentativa de Homicídio", FamiliaCriminal.CONTRA_A_VIDA),
        ("Disparo de Arma de Fogo", FamiliaCriminal.ARMAS_E_DROGAS),
        ("Ameaça", FamiliaCriminal.VIOLENCIA_INTERPESSOAL),
        ("Homicídio Culposo", None),
        ("Lesão Corporal Culposa na Direção de Veículo", None),
        ("Pichação", None),
    ],
)
def test_cada_natureza_pertence_a_no_maximo_uma_familia(natureza: str, familia: FamiliaCriminal | None) -> None:
    assert familia_criminal(natureza) == familia


@pytest.mark.parametrize(
    ("a", "b", "afins"),
    [
        ("Roubo a Transeunte", "Extorsão", True),
        ("Disparo de Arma de Fogo", "Porte Ilegal de Arma", True),
        ("Disparo de Arma de Fogo", "Homicídio", False),
        ("Homicídio Culposo", "Homicídio", False),
        ("Homicídio Culposo", "Lesão Corporal", False),
        ("Tentativa de Latrocínio", "Homicídio", False),
        ("Tentativa de Latrocínio", "Roubo", True),
        ("Pichação", "Dano", False),
    ],
)
def test_naturezas_afins_exigem_a_mesma_familia(a: str, b: str, afins: bool) -> None:
    assert pertencem_mesma_familia(a, b) is afins


def test_termos_das_familias_nao_se_repetem_nem_sao_redundantes() -> None:
    """Termo contido em outro da mesma família é redundante pela busca por substring."""
    termos = [t for termos in FAMILIAS_CRIMINAIS.values() for t in termos]
    assert len(termos) == len(set(termos))
    for familia, termos_familia in FAMILIAS_CRIMINAIS.items():
        for termo in termos_familia:
            assert not any(outro != termo and outro in termo for outro in termos_familia), (familia, termo)
