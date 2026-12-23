"""Configurações do projeto: séries coletadas, datas e caminhos."""

from datetime import date
from pathlib import Path

# Códigos das séries no SGS (Sistema Gerenciador de Séries Temporais) do BCB.
SERIES: dict[str, int] = {
    "dolar": 1,    # Taxa de câmbio livre - dólar americano (venda) - PTAX, diária, R$/US$
    "selic": 432,  # Taxa de juros - meta Selic definida pelo Copom, diária, % a.a.
    "ipca": 433,   # IPCA - variação mensal, % no mês
}

DATA_INICIAL = date(2015, 1, 1)

RAIZ = Path(__file__).resolve().parent.parent
CAMINHO_BANCO = RAIZ / "data" / "indicadores.db"
PASTA_RELATORIOS = RAIZ / "reports"
