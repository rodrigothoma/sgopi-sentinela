"""Migrações Alembic: ida e volta completa no SQLite e downgrade da 0008 com o nome legado da FK.

O PostgreSQL é exercitado no CI (job de migrações, ``downgrade base``); aqui roda só o SQLite.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
import sqlalchemy as sa
from alembic import command
from alembic.config import Config

MIGRACOES = Path(__file__).resolve().parents[2] / "src" / "infrastructure" / "database" / "migrations"


def _carregar_0008() -> ModuleType:
    caminho = MIGRACOES / "versions" / "0008_inqueritos_laudos_medidas.py"
    spec = importlib.util.spec_from_file_location("migracao_0008", caminho)
    assert spec is not None and spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _engine_com_fk(nome_fk: str | None) -> sa.Engine:
    """Tabelas mínimas com a FK ``ocorrencias.inquerito_id`` nomeada como num banco antigo ou novo."""
    engine = sa.create_engine("sqlite://")
    restricao = f"CONSTRAINT {nome_fk} " if nome_fk else ""
    with engine.begin() as conexao:
        conexao.exec_driver_sql("CREATE TABLE inqueritos (id CHAR(32) PRIMARY KEY)")
        conexao.exec_driver_sql(
            "CREATE TABLE ocorrencias (id CHAR(32) PRIMARY KEY, inquerito_id CHAR(32), "
            f"{restricao}FOREIGN KEY (inquerito_id) REFERENCES inqueritos (id))"
        )
    return engine


@pytest.mark.parametrize(
    "nome_no_banco",
    ["ocorrencias_inquerito_id_fkey", "fk_ocorrencias_inquerito_id_inqueritos"],
    ids=["legado-antes-de-f6b31b7", "atual"],
)
def test_downgrade_0008_encontra_a_fk_pelo_nome_real(nome_no_banco: str) -> None:
    migracao = _carregar_0008()
    engine = _engine_com_fk(nome_no_banco)
    with engine.connect() as conexao:
        assert migracao.nome_fk_inquerito(conexao) == nome_no_banco
    engine.dispose()


def test_downgrade_0008_sem_fk_nomeada_nao_tenta_remover_restricao() -> None:
    migracao = _carregar_0008()
    engine = _engine_com_fk(None)
    with engine.connect() as conexao:
        assert migracao.nome_fk_inquerito(conexao) is None
    engine.dispose()


def test_migracoes_sobem_ate_head_e_descem_ate_base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    banco = tmp_path / "migracoes.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{banco}")
    config = Config()  # sem arquivo .ini: o env.py não reconfigura o logging da suíte
    config.set_main_option("script_location", str(MIGRACOES))

    command.upgrade(config, "head")
    command.downgrade(config, "base")

    engine = sa.create_engine(f"sqlite:///{banco}")
    tabelas = set(sa.inspect(engine).get_table_names())
    engine.dispose()
    assert tabelas == {"alembic_version"}
