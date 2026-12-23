"""Testes do SQLite: upsert sem duplicar e coleta incremental."""

from datetime import date

import pytest

from src import main, storage


@pytest.fixture
def conexao():
    """Banco em memória, descartado ao fim de cada teste."""
    con = storage.conectar(":memory:")
    yield con
    con.close()


def test_salvar_duas_vezes_nao_duplica(conexao):
    pontos = [(date(2026, 12, 21), 5.6759), (date(2026, 12, 22), 5.6635)]

    assert storage.salvar_pontos(conexao, "dolar", pontos) == 2
    assert storage.salvar_pontos(conexao, "dolar", pontos) == 0
    assert storage.contar_linhas(conexao, "dolar") == 2


def test_upsert_atualiza_valor_revisado(conexao):
    storage.salvar_pontos(conexao, "ipca", [(date(2026, 11, 1), 0.30)])
    storage.salvar_pontos(conexao, "ipca", [(date(2026, 11, 1), 0.36)])

    serie = storage.carregar_serie(conexao, "ipca")
    assert serie.tolist() == [0.36]


def test_mesma_data_em_series_diferentes_nao_conflita(conexao):
    storage.salvar_pontos(conexao, "dolar", [(date(2026, 12, 22), 5.6635)])
    storage.salvar_pontos(conexao, "selic", [(date(2026, 12, 22), 13.75)])

    assert storage.contar_linhas(conexao, "dolar") == 1
    assert storage.contar_linhas(conexao, "selic") == 1


def test_coleta_incremental_busca_so_depois_da_ultima_data(conexao, monkeypatch):
    storage.salvar_pontos(conexao, "dolar", [(date(2026, 12, 18), 5.6807)])
    chamadas = []

    def buscar_falso(codigo, inicio, fim):
        chamadas.append((codigo, inicio, fim))
        return [(date(2026, 12, 21), 5.6759), (date(2026, 12, 22), 5.6635)]

    monkeypatch.setattr(main.client_bcb, "buscar_serie", buscar_falso)

    novas = main.coletar_serie(conexao, "dolar", 1, hoje=date(2026, 12, 23))

    assert chamadas == [(1, date(2026, 12, 19), date(2026, 12, 23))]
    assert novas == 2
    assert storage.ultima_data(conexao, "dolar") == date(2026, 12, 22)


def test_coleta_em_banco_vazio_comeca_em_2015(conexao, monkeypatch):
    chamadas = []
    monkeypatch.setattr(main.client_bcb, "buscar_serie",
                        lambda codigo, inicio, fim: chamadas.append(inicio) or [])

    main.coletar_serie(conexao, "ipca", 433, hoje=date(2026, 12, 23))

    assert chamadas == [date(2015, 1, 1)]
