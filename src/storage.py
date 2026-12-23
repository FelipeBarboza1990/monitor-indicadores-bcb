"""Persistência das séries no SQLite, com upsert incremental."""

import sqlite3
from datetime import date
from pathlib import Path

import pandas as pd

SCHEMA = """
CREATE TABLE IF NOT EXISTS indicadores (
    serie TEXT NOT NULL,   -- nome da série: dolar, selic, ipca
    data  TEXT NOT NULL,   -- data ISO (aaaa-mm-dd)
    valor REAL NOT NULL,
    PRIMARY KEY (serie, data)
)
"""

UPSERT = """
INSERT INTO indicadores (serie, data, valor) VALUES (?, ?, ?)
ON CONFLICT (serie, data) DO UPDATE SET valor = excluded.valor
"""


def conectar(caminho: Path | str) -> sqlite3.Connection:
    """Abre (ou cria) o banco e garante que a tabela exista."""
    if caminho != ":memory:":
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(caminho)
    conexao.execute(SCHEMA)
    return conexao


def ultima_data(conexao: sqlite3.Connection, serie: str) -> date | None:
    """Retorna a data mais recente salva para a série, ou None se ainda não houver dados."""
    (resultado,) = conexao.execute(
        "SELECT MAX(data) FROM indicadores WHERE serie = ?", (serie,)
    ).fetchone()
    return date.fromisoformat(resultado) if resultado else None


def contar_linhas(conexao: sqlite3.Connection, serie: str) -> int:
    """Quantidade de registros salvos para a série."""
    (total,) = conexao.execute(
        "SELECT COUNT(*) FROM indicadores WHERE serie = ?", (serie,)
    ).fetchone()
    return total


def salvar_pontos(conexao: sqlite3.Connection, serie: str, pontos: list[tuple[date, float]]) -> int:
    """Insere ou atualiza os pontos (upsert) e retorna quantas linhas novas entraram."""
    antes = contar_linhas(conexao, serie)
    with conexao:  # transação: confirma tudo ou nada
        conexao.executemany(UPSERT, [(serie, dia.isoformat(), valor) for dia, valor in pontos])
    return contar_linhas(conexao, serie) - antes


def carregar_serie(conexao: sqlite3.Connection, serie: str) -> pd.Series:
    """Lê a série do banco como pd.Series indexada por data (ordem crescente)."""
    df = pd.read_sql_query(
        "SELECT data, valor FROM indicadores WHERE serie = ? ORDER BY data",
        conexao,
        params=(serie,),
        parse_dates=["data"],
    )
    return df.set_index("data")["valor"].rename(serie)
