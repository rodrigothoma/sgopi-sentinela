"""Entidade Viatura: máquina de estados, janela de telemetria, sinal (RF02, RNF04*)."""
from datetime import UTC, datetime, timedelta

import pytest

from domain.shared.exceptions import CampoObrigatorioError, ConflitoError, TransicaoInvalidaError, ValorInvalidoError
from domain.shared.geo import Coordenada
from domain.viatura.entity import SituacaoViatura, Viatura

AGORA = datetime(2026, 9, 13, 12, 0, tzinfo=UTC)
C = Coordenada(-29.78, -55.79)


def test_normaliza_prefixo_e_placa():
    v = Viatura(prefixo=" vtr-01 ", placa="iab 1a23")
    assert v.prefixo == "VTR-01" and v.placa == "IAB1A23" and v.situacao == SituacaoViatura.DISPONIVEL


@pytest.mark.parametrize("kw", [dict(prefixo="", placa="X"), dict(prefixo="X", placa=" ")])
def test_campos_obrigatorios(kw):
    with pytest.raises(CampoObrigatorioError):
        Viatura(**kw)


def test_registrar_posicao_dentro_da_janela():
    v = Viatura("VTR-01", "AAA1111")
    v.registrar_posicao(C, AGORA - timedelta(seconds=30), AGORA, 60)
    assert v.ultima_posicao.coordenada == C and v.sinal(AGORA, 60) == "OK"


@pytest.mark.parametrize("desvio", [61, -61, 3600])
def test_posicao_fora_da_janela_e_rejeitada_e_anterior_mantida(desvio):
    v = Viatura("VTR-01", "AAA1111")
    v.registrar_posicao(C, AGORA, AGORA, 60)
    with pytest.raises(ValorInvalidoError) as exc:
        v.registrar_posicao(Coordenada(0, 0), AGORA + timedelta(seconds=desvio), AGORA, 60)
    assert exc.value.chave == "telemetria.timestamp_fora_da_janela"
    assert v.ultima_posicao.coordenada == C  # RNF04*


def test_posicao_retroativa_rejeitada():
    v = Viatura("VTR-01", "AAA1111")
    v.registrar_posicao(C, AGORA, AGORA, 60)
    with pytest.raises(ValorInvalidoError):
        v.registrar_posicao(C, AGORA - timedelta(seconds=10), AGORA, 60)


def test_posicao_sem_fuso_rejeitada():
    with pytest.raises(ValorInvalidoError):
        Viatura("VTR-01", "AAA1111").registrar_posicao(C, datetime(2026, 9, 13, 12), AGORA, 60)


def test_sinal_sem_posicao_e_sem_sinal():
    v = Viatura("VTR-01", "AAA1111")
    assert v.sinal(AGORA, 60) == "SEM_POSICAO" and not v.posicao_valida(AGORA, 60)
    v.registrar_posicao(C, AGORA, AGORA, 60)
    assert v.sinal(AGORA + timedelta(seconds=61), 60) == "SEM_SINAL"
    assert v.sinal(AGORA + timedelta(seconds=60), 60) == "OK"


def test_ciclo_despacho_liberacao():
    v = Viatura("VTR-01", "AAA1111")
    v.despachar(AGORA)
    assert v.situacao == SituacaoViatura.EM_DESLOCAMENTO and not v.despachavel and v.versao == 2
    with pytest.raises(TransicaoInvalidaError):
        v.marcar_indisponivel(AGORA)  # RF02 aceite 2
    with pytest.raises(TransicaoInvalidaError):
        v.despachar(AGORA)
    v.chegar_ao_local(AGORA)
    assert v.situacao == SituacaoViatura.OPERANDO
    v.liberar(AGORA)
    assert v.situacao == SituacaoViatura.DISPONIVEL and v.despachavel



def test_chegada_ja_registrada_e_conflito_sem_nova_transicao():
    v = Viatura("VTR-01", "AAA1111", situacao=SituacaoViatura.EM_DESLOCAMENTO)
    v.chegar_ao_local(AGORA)
    versao = v.versao
    with pytest.raises(ConflitoError) as erro:
        v.chegar_ao_local(AGORA + timedelta(seconds=5))
    assert erro.value.chave == "viatura.chegada_ja_registrada"
    assert v.situacao == SituacaoViatura.OPERANDO and v.versao == versao


@pytest.mark.parametrize("situacao", [SituacaoViatura.DISPONIVEL, SituacaoViatura.INDISPONIVEL])
def test_chegada_sem_deslocamento_e_transicao_invalida(situacao: SituacaoViatura) -> None:
    v = Viatura("VTR-01", "AAA1111", situacao=situacao)
    with pytest.raises(TransicaoInvalidaError) as erro:
        v.chegar_ao_local(AGORA)
    assert erro.value.chave == "viatura.transicao_invalida"
    assert v.situacao == situacao and v.versao == 1

def test_indisponivel_manual():
    v = Viatura("VTR-01", "AAA1111")
    v.marcar_indisponivel(AGORA)
    with pytest.raises(TransicaoInvalidaError):
        v.despachar(AGORA)
    with pytest.raises(TransicaoInvalidaError):
        v.marcar_indisponivel(AGORA)
    v.marcar_disponivel(AGORA)
    assert v.despachavel


def test_responsavel_opcional_e_normalizado() -> None:
    v = Viatura("VTR-01", "AAA1111")
    assert getattr(v, "responsavel", "ausente") is None
    v.alterar_cadastro(" vtr-02 ", "bbb 2222", " Ana Souza ", AGORA)
    assert (v.prefixo, v.placa, v.responsavel, v.versao) == ("VTR-02", "BBB2222", "Ana Souza", 2)
    v.alterar_cadastro(v.prefixo, v.placa, "  ", AGORA)
    assert v.responsavel is None


def test_exclusao_logica_preserva_cadastro_e_impede_despacho() -> None:
    v = Viatura("VTR-01", "AAA1111")
    assert getattr(v, "ativo", False)
    v.excluir(AGORA)
    assert not v.ativo and not v.despachavel
    assert v.situacao == SituacaoViatura.INDISPONIVEL and v.versao == 2
    assert v.prefixo == "VTR-01"


@pytest.mark.parametrize("situacao", [SituacaoViatura.EM_DESLOCAMENTO, SituacaoViatura.OPERANDO])
def test_nao_exclui_viatura_em_atendimento(situacao: SituacaoViatura) -> None:
    v = Viatura("VTR-01", "AAA1111", situacao=situacao)
    assert hasattr(v, "excluir")
    with pytest.raises(TransicaoInvalidaError):
        v.excluir(AGORA)


@pytest.mark.parametrize("campo,valor", [("prefixo", "P" * 21), ("placa", "A" * 11), ("responsavel", "A" * 121)])
def test_limites_do_cadastro(campo: str, valor: str) -> None:
    dados = {"prefixo": "VTR-01", "placa": "ABC1234", campo: valor}
    with pytest.raises(ValorInvalidoError) as erro:
        Viatura(**dados)
    assert erro.value.chave == "viatura.cadastro_longo"


def test_exigir_chegada_possivel_aceita_viatura_em_deslocamento_sem_mutar():
    v = Viatura("VTR-01", "AAA1111", situacao=SituacaoViatura.EM_DESLOCAMENTO)
    v.exigir_chegada_possivel()
    assert v.situacao == SituacaoViatura.EM_DESLOCAMENTO and v.versao == 1


def test_exigir_chegada_possivel_recusa_chegada_ja_registrada():
    v = Viatura("VTR-01", "AAA1111", situacao=SituacaoViatura.OPERANDO)
    with pytest.raises(ConflitoError) as erro:
        v.exigir_chegada_possivel()
    assert erro.value.chave == "viatura.chegada_ja_registrada"


@pytest.mark.parametrize("situacao", [SituacaoViatura.DISPONIVEL, SituacaoViatura.INDISPONIVEL])
def test_exigir_chegada_possivel_recusa_viatura_sem_deslocamento(situacao: SituacaoViatura) -> None:
    v = Viatura("VTR-01", "AAA1111", situacao=situacao)
    with pytest.raises(TransicaoInvalidaError) as erro:
        v.exigir_chegada_possivel()
    assert erro.value.chave == "viatura.transicao_invalida" and v.versao == 1
