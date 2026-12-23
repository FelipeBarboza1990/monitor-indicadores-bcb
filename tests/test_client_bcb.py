"""Testes do cliente da API (sem rede: requests.get é substituído por um mock)."""

import json
from datetime import date, timedelta
from unittest.mock import patch

import pytest
import requests

from src import client_bcb
from src.client_bcb import ErroAPIBCB, buscar_serie, gerar_janelas, parse_resposta, requisitar_com_retry

URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados"


def resposta_falsa(status: int, corpo: str) -> requests.Response:
    """Cria um requests.Response com status e corpo definidos."""
    resposta = requests.Response()
    resposta.status_code = status
    resposta._content = corpo.encode("utf-8")
    return resposta


def test_parse_resposta_converte_data_brasileira_e_valor_texto():
    dados = [
        {"data": "02/01/2015", "valor": "2.6923"},
        {"data": "01/08/2026", "valor": "-0.32"},
    ]
    assert parse_resposta(dados) == [(date(2015, 1, 2), 2.6923), (date(2026, 8, 1), -0.32)]


def test_gerar_janelas_cobre_o_periodo_sem_buracos_nem_sobreposicao():
    inicio, fim = date(2015, 1, 1), date(2026, 12, 23)
    janelas = gerar_janelas(inicio, fim)

    assert janelas[0][0] == inicio
    assert janelas[-1][1] == fim
    for (_, fim_anterior), (ini_seguinte, _) in zip(janelas, janelas[1:]):
        assert ini_seguinte == fim_anterior + timedelta(days=1)
    # limite da API para séries diárias: 10 anos por consulta
    assert all(fim_j - ini_j < timedelta(days=10 * 365) for ini_j, fim_j in janelas)


@patch("src.client_bcb.time.sleep")
@patch("src.client_bcb.requests.get")
def test_retry_recupera_apos_falhas_temporarias(mock_get, mock_sleep):
    mock_get.side_effect = [
        requests.ConnectionError("rede caiu"),
        resposta_falsa(503, "Service Unavailable"),
        resposta_falsa(200, '[{"data": "22/12/2026", "valor": "5.6635"}]'),
    ]

    assert requisitar_com_retry(URL, {}) == [{"data": "22/12/2026", "valor": "5.6635"}]
    assert mock_get.call_count == 3
    assert [c.args[0] for c in mock_sleep.call_args_list] == [2.0, 4.0]  # backoff exponencial


@patch("src.client_bcb.time.sleep")
@patch("src.client_bcb.requests.get")
def test_retry_desiste_e_levanta_erro_claro(mock_get, _mock_sleep):
    mock_get.return_value = resposta_falsa(500, "Internal Server Error")

    with pytest.raises(ErroAPIBCB, match="3 tentativas"):
        requisitar_com_retry(URL, {})
    assert mock_get.call_count == client_bcb.TENTATIVAS


@patch("src.client_bcb.requests.get")
def test_404_sem_valores_no_periodo_vira_lista_vazia(mock_get):
    corpo = '{"erro":{"statusCode":404,"detail":"SGSNegocioException: Value(s) not found"}}'
    mock_get.return_value = resposta_falsa(404, corpo)

    assert requisitar_com_retry(URL, {}) == []
    assert mock_get.call_count == 1


@patch("src.client_bcb.requests.get")
def test_serie_inexistente_levanta_erro_sem_repetir(mock_get):
    mock_get.return_value = resposta_falsa(404, "A serie nao existe!")

    with pytest.raises(ErroAPIBCB, match="HTTP 404"):
        requisitar_com_retry(URL, {})
    assert mock_get.call_count == 1


@patch("src.client_bcb.requests.get")
def test_buscar_serie_descarta_datas_futuras_da_meta_selic(mock_get):
    dados = [{"data": "23/12/2026", "valor": "13.75"}, {"data": "24/12/2026", "valor": "13.75"}]
    mock_get.return_value = resposta_falsa(200, json.dumps(dados))

    pontos = buscar_serie(432, date(2026, 12, 23), date(2026, 12, 23))

    assert pontos == [(date(2026, 12, 23), 13.75)]
    params = mock_get.call_args.kwargs["params"]
    assert params["dataInicial"] == "23/12/2026" and params["dataFinal"] == "23/12/2026"
