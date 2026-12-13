"""Testes unitários da entidade LaudoPericial (RF07 / UC07)."""
from datetime import datetime, timezone
from uuid import uuid4

import pytest

from domain.laudo.entity import LaudoPericial, StatusLaudo, TipoPericia
from domain.shared.exceptions import CampoObrigatorioError, ConflitoError, ValorInvalidoError
from domain.shared.integridade import TAMANHO_HASH_SHA256


def test_solicitar_laudo_sucesso():
    solicitante_id = uuid4()
    oc_id = uuid4()
    agora = datetime.now(timezone.utc)

    laudo = LaudoPericial.solicitar(
        numero_referencia="LP-2026-000001",
        tipo_pericia=TipoPericia.BALISTICA,
        descricao_solicitacao="Exame de confronto balístico nos projéteis encontrados no local",
        solicitante_id=solicitante_id,
        instante=agora,
        ocorrencia_id=oc_id,
    )
    assert laudo.numero_referencia == "LP-2026-000001"
    assert laudo.status == StatusLaudo.SOLICITADO
    assert laudo.tipo_pericia == TipoPericia.BALISTICA
    assert laudo.ocorrencia_id == oc_id


def test_solicitar_laudo_validacoes():
    agora = datetime.now(timezone.utc)
    # Sem ocorrência nem inquérito
    with pytest.raises(CampoObrigatorioError):
        LaudoPericial.solicitar(
            numero_referencia="LP-2026-000001",
            tipo_pericia=TipoPericia.TOXICOLOGICA,
            descricao_solicitacao="Exame toxicológico completo da substância apreendida",
            solicitante_id=uuid4(),
            instante=agora,
        )

    # Descrição curta
    with pytest.raises(CampoObrigatorioError):
        LaudoPericial.solicitar(
            numero_referencia="LP-2026-000001",
            tipo_pericia=TipoPericia.TOXICOLOGICA,
            descricao_solicitacao="Curta",
            solicitante_id=uuid4(),
            instante=agora,
            ocorrencia_id=uuid4(),
        )


def test_iniciar_analise_e_anexar_laudo():
    agora = datetime.now(timezone.utc)
    laudo = LaudoPericial.solicitar(
        numero_referencia="LP-2026-000001",
        tipo_pericia=TipoPericia.VEICULAR,
        descricao_solicitacao="Perícia metalográfica de adulteração de chassi de veículo",
        solicitante_id=uuid4(),
        instante=agora,
        ocorrencia_id=uuid4(),
    )

    perito_id = uuid4()
    laudo.iniciar_analise(perito_id, agora)
    assert laudo.status == StatusLaudo.EM_ANALISE
    assert laudo.perito_id == perito_id

    hash_valido = "a" * 64
    laudo.anexar_laudo_concluido(
        perito_id=perito_id,
        conclusoes_tecnicas="Constatou-se remarcação química e lixamento do chassi original",
        arquivo_chave="laudos/lp2026000001.pdf",
        arquivo_nome="laudo_pericial_veicular.pdf",
        hash_sha256=hash_valido,
        instante=agora,
    )
    assert laudo.status == StatusLaudo.CONCLUIDO
    assert laudo.hash_sha256 == hash_valido
    assert laudo.concluido_em == agora

    # Não permite sobrescrever laudo já concluído
    with pytest.raises(ConflitoError):
        laudo.anexar_laudo_concluido(
            perito_id=perito_id,
            conclusoes_tecnicas="Nova conclusão",
            arquivo_chave="laudos/novo.pdf",
            arquivo_nome="novo.pdf",
            hash_sha256=hash_valido,
            instante=agora,
        )


# ------------------------------------------------- tamanho do hash SHA-256

INSTANTE = datetime(2026, 9, 13, 12, 0, tzinfo=timezone.utc)


def _laudo_em_analise() -> LaudoPericial:
    laudo = LaudoPericial.solicitar(
        numero_referencia="LP-2026-000002",
        tipo_pericia=TipoPericia.VEICULAR,
        descricao_solicitacao="Perícia metalográfica de adulteração de chassi de veículo",
        solicitante_id=uuid4(),
        instante=INSTANTE,
        ocorrencia_id=uuid4(),
    )
    laudo.iniciar_analise(uuid4(), INSTANTE)
    return laudo


def _anexar(laudo: LaudoPericial, hash_sha256: str) -> None:
    laudo.anexar_laudo_concluido(
        perito_id=uuid4(),
        conclusoes_tecnicas="Constatou-se remarcação química e lixamento do chassi original",
        arquivo_chave="laudos/lp2026000002.pdf",
        arquivo_nome="laudo.pdf",
        hash_sha256=hash_sha256,
        instante=INSTANTE,
    )


@pytest.mark.parametrize(
    "hash_sha256",
    ["0123456789abcdef" * 4, "ABCDEF0123456789" * 4],
    ids=["hexadecimal", "maiusculo_preservado"],
)
def test_anexar_laudo_aceita_hash_com_tamanho_exato_sem_normalizar(hash_sha256):
    laudo = _laudo_em_analise()
    _anexar(laudo, hash_sha256)
    assert laudo.status == StatusLaudo.CONCLUIDO
    assert laudo.hash_sha256 == hash_sha256


@pytest.mark.parametrize(
    "hash_sha256",
    ["", "a" * (TAMANHO_HASH_SHA256 - 1), "a" * (TAMANHO_HASH_SHA256 + 1), "z" * TAMANHO_HASH_SHA256],
    ids=["vazio", "um_a_menos", "um_a_mais", "tamanho_certo_nao_hexadecimal"],
)
def test_anexar_laudo_recusa_hash_que_nao_e_sha256_hexadecimal(hash_sha256):
    laudo = _laudo_em_analise()
    with pytest.raises(ValorInvalidoError) as erro:
        _anexar(laudo, hash_sha256)
    assert erro.value.chave == "laudo.hash_invalido"
    assert str(erro.value) == "Hash SHA-256 do arquivo inválido."
    assert laudo.status == StatusLaudo.EM_ANALISE
    assert laudo.hash_sha256 is None


def _laudo_solicitado() -> LaudoPericial:
    return LaudoPericial.solicitar(
        numero_referencia="LP-2026-000009",
        tipo_pericia=TipoPericia.BALISTICA,
        descricao_solicitacao="Exame de confronto balístico nos projéteis encontrados no local",
        solicitante_id=uuid4(),
        instante=datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc),
        ocorrencia_id=uuid4(),
    )


def test_exigir_anexavel_aceita_laudo_aberto_sem_alterar_nada():
    laudo = _laudo_solicitado()
    versao = laudo.versao

    laudo.exigir_anexavel("Constatou-se remarcação química e lixamento do chassi original")

    assert laudo.status == StatusLaudo.SOLICITADO and laudo.versao == versao


def test_exigir_anexavel_recusa_laudo_ja_concluido():
    laudo = _laudo_solicitado()
    laudo.anexar_laudo_concluido(
        perito_id=uuid4(), conclusoes_tecnicas="Constatou-se remarcação química e lixamento do chassi original",
        arquivo_chave="arquivo-1", arquivo_nome="laudo.pdf", hash_sha256="a" * TAMANHO_HASH_SHA256,
        instante=datetime(2026, 11, 2, 12, 0, tzinfo=timezone.utc),
    )

    with pytest.raises(ConflitoError) as erro:
        laudo.exigir_anexavel("Constatou-se remarcação química e lixamento do chassi original")
    assert erro.value.chave == "laudo.ja_concluido"


def test_exigir_anexavel_recusa_conclusoes_curtas():
    with pytest.raises(ValorInvalidoError) as erro:
        _laudo_solicitado().exigir_anexavel("curta")
    assert erro.value.chave == "laudo.conclusoes_curtas"
