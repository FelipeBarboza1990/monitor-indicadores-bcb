"""Cliente da API SGS do Banco Central, com timeout, retry e janelas de consulta."""

import logging
import time
from datetime import date, datetime, timedelta

import requests

URL_BASE = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"
TIMEOUT_SEGUNDOS = 30
TENTATIVAS = 3
ESPERA_INICIAL_SEGUNDOS = 2.0
STATUS_TEMPORARIOS = {429, 500, 502, 503, 504}
ANOS_POR_JANELA = 5  # a API limita séries diárias a 10 anos por consulta

logger = logging.getLogger(__name__)


class ErroAPIBCB(Exception):
    """Falha ao consultar a API do Banco Central."""


def parse_resposta(dados: list[dict]) -> list[tuple[date, float]]:
    """Converte a resposta da API ([{"data": "dd/mm/aaaa", "valor": "1.23"}]) em (data, valor)."""
    pontos = []
    for item in dados:
        dia = datetime.strptime(item["data"], "%d/%m/%Y").date()
        pontos.append((dia, float(item["valor"])))
    return pontos


def gerar_janelas(inicio: date, fim: date, anos: int = ANOS_POR_JANELA) -> list[tuple[date, date]]:
    """Divide o período [inicio, fim] em janelas consecutivas de no máximo `anos` anos."""
    janelas = []
    atual = inicio
    while atual <= fim:
        fim_janela = min(date(atual.year + anos, atual.month, 1) - timedelta(days=1), fim)
        janelas.append((atual, fim_janela))
        atual = fim_janela + timedelta(days=1)
    return janelas


def requisitar_com_retry(url: str, params: dict) -> list[dict]:
    """Faz o GET com timeout; repete com espera crescente (2s, 4s...) em falhas temporárias."""
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            resposta = requests.get(url, params=params, timeout=TIMEOUT_SEGUNDOS)
        except (requests.ConnectionError, requests.Timeout) as erro:
            motivo = f"erro de conexão: {erro}"
        else:
            if resposta.status_code == 200:
                return resposta.json()
            # A API devolve 404 "Value(s) not found" quando não há dados no período.
            if resposta.status_code == 404 and "not found" in resposta.text:
                return []
            if resposta.status_code not in STATUS_TEMPORARIOS:
                raise ErroAPIBCB(f"HTTP {resposta.status_code} em {url}: {resposta.text[:200]}")
            motivo = f"HTTP {resposta.status_code}"

        if tentativa < TENTATIVAS:
            espera = ESPERA_INICIAL_SEGUNDOS * 2 ** (tentativa - 1)
            logger.warning("Tentativa %d/%d falhou (%s). Nova tentativa em %.0fs.",
                           tentativa, TENTATIVAS, motivo, espera)
            time.sleep(espera)

    raise ErroAPIBCB(f"Falha após {TENTATIVAS} tentativas em {url} (último erro: {motivo})")


def buscar_serie(codigo: int, inicio: date, fim: date) -> list[tuple[date, float]]:
    """Busca a série `codigo` entre `inicio` e `fim`, consultando em janelas de até 5 anos."""
    url = URL_BASE.format(codigo=codigo)
    pontos = []
    for ini_janela, fim_janela in gerar_janelas(inicio, fim):
        params = {
            "formato": "json",
            "dataInicial": ini_janela.strftime("%d/%m/%Y"),
            "dataFinal": fim_janela.strftime("%d/%m/%Y"),
        }
        pontos.extend(parse_resposta(requisitar_com_retry(url, params)))
    # A meta Selic é publicada com datas futuras (até a próxima reunião do Copom); descartamos.
    return [(dia, valor) for dia, valor in pontos if dia <= fim]
