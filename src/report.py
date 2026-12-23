"""Gera o relatório em Markdown e os gráficos PNG a partir do banco."""

import logging
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from matplotlib.dates import num2date
from matplotlib.figure import Figure  # API orientada a objetos: não abre janela, roda no CI
from matplotlib.ticker import FuncFormatter

from src import indicadores
from src.storage import carregar_serie

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

logger = logging.getLogger(__name__)


def formatar_numero(valor: float, casas: int = 2) -> str:
    """Formata no padrão brasileiro: 1234.5 -> '1.234,50'."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def formatar_data(dia: date) -> str:
    """Data no formato dd/mm/aaaa."""
    return dia.strftime("%d/%m/%Y")


def formatar_mes(dia: datetime) -> str:
    """Mês abreviado em português: 'nov/2026'."""
    return f"{MESES[dia.month - 1]}/{dia.year}"


def grafico_dolar_12m(dolar: pd.Series, caminho: Path) -> None:
    """Linha do dólar PTAX nos últimos 12 meses, com o último valor destacado."""
    ultimo_ano = dolar[dolar.index > dolar.index[-1] - pd.DateOffset(years=1)]
    fig = Figure(figsize=(10, 5))
    ax = fig.subplots()
    ax.plot(ultimo_ano.index, ultimo_ano.values, color="#1f5f99", linewidth=1.8,
            label="PTAX venda")
    # "\$" evita que o Matplotlib interprete o cifrão como fórmula matemática.
    ax.scatter(ultimo_ano.index[-1], ultimo_ano.iloc[-1], color="#c0392b", zorder=3,
               label=f"Último valor: R\\$ {formatar_numero(ultimo_ano.iloc[-1], 4)}")
    ax.legend(loc="best")
    ax.set_title(f"Dólar PTAX (venda): últimos 12 meses, até {formatar_data(ultimo_ano.index[-1])}")
    ax.set_xlabel("Mês")
    ax.set_ylabel("R\\$ por US\\$")
    ax.xaxis.set_major_formatter(FuncFormatter(
        lambda x, _: formatar_mes(num2date(x))))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: formatar_numero(y, 2)))
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, "Fonte: Banco Central do Brasil, SGS série 1", fontsize=8, color="gray")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(caminho, dpi=120)


def grafico_selic_ipca(selic: pd.Series, ipca_12m: pd.Series, caminho: Path) -> None:
    """Meta Selic (degraus) contra o IPCA acumulado em 12 meses."""
    fig = Figure(figsize=(10, 5))
    ax = fig.subplots()
    ax.step(selic.index, selic.values, where="post", color="#1f5f99", linewidth=1.8,
            label="Meta Selic (% a.a.)")
    ax.plot(ipca_12m.index, ipca_12m.values, color="#d35400", linewidth=1.8,
            label="IPCA acumulado em 12 meses (%)")
    ax.set_title("Selic x IPCA 12 meses desde 2015")
    ax.set_xlabel("Ano")
    ax.set_ylabel("% ao ano")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: formatar_numero(y, 0)))
    ax.set_ylim(0, max(selic.max(), ipca_12m.max()) * 1.2)  # 20% de folga no topo para a legenda
    ax.legend(loc="upper center", ncol=2)
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, "Fonte: Banco Central do Brasil, SGS séries 432 e 433. "
             "O IPCA 12 meses começa em dez/2015 (precisa de 12 meses de histórico).",
             fontsize=8, color="gray")
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(caminho, dpi=120)


def montar_markdown(dolar: pd.Series, selic: pd.Series, ipca: pd.Series,
                    ipca_12m: pd.Series, hoje: date) -> str:
    """Monta o texto do relatório com os números calculados."""
    var_7d = indicadores.variacao_percentual(dolar, 7)
    var_30d = indicadores.variacao_percentual(dolar, 30)
    var_12m = indicadores.variacao_percentual(dolar, 365)
    ultimo_ano = dolar[dolar.index > dolar.index[-1] - pd.DateOffset(years=1)]
    semanas_alerta, semanas_total = indicadores.semanas_acima_do_limite(dolar)
    real = indicadores.juro_real(selic.iloc[-1], ipca_12m.iloc[-1])
    limite = formatar_numero(indicadores.LIMITE_ALERTA_DOLAR, 0)

    if indicadores.dolar_em_alerta(var_7d):
        direcao = "subiu" if var_7d > 0 else "caiu"
        alerta = (f"> **ALERTA:** o dólar {direcao} {formatar_numero(abs(var_7d))}% em 7 dias "
                  f"(limite: {limite}%).")
    else:
        alerta = (f"Sem alerta: o dólar variou {formatar_numero(var_7d)}% em 7 dias "
                  f"(limite: {limite}% para cima ou para baixo).")

    inicio_12m = ipca_12m.index[-1] - pd.DateOffset(months=11)
    linhas = [
        "# Relatório de indicadores econômicos",
        "",
        f"Gerado em {hoje.strftime('%d/%m/%Y')} a partir da API SGS do Banco Central do Brasil.",
        "",
        "## Alerta do dólar",
        "",
        alerta,
        "",
        "## Últimos valores",
        "",
        "| Indicador | Valor | Referência |",
        "|---|---:|---|",
        f"| Dólar PTAX venda | R$ {formatar_numero(dolar.iloc[-1], 4)} | {formatar_data(dolar.index[-1])} |",
        f"| Meta Selic | {formatar_numero(selic.iloc[-1])}% a.a. | {formatar_data(selic.index[-1])} |",
        f"| IPCA do mês | {formatar_numero(ipca.iloc[-1])}% | {formatar_mes(ipca.index[-1])} |",
        f"| IPCA acumulado em 12 meses | {formatar_numero(ipca_12m.iloc[-1])}% | "
        f"{formatar_mes(inicio_12m)} a {formatar_mes(ipca_12m.index[-1])} |",
        f"| Juro real (Selic descontada do IPCA 12 meses) | {formatar_numero(real)}% a.a. | "
        f"{formatar_data(selic.index[-1])} |",
        "",
        "## Dólar",
        "",
        "| Variação 7 dias | Variação 30 dias | Variação 12 meses |",
        "|---:|---:|---:|",
        f"| {formatar_numero(var_7d)}% | {formatar_numero(var_30d)}% | {formatar_numero(var_12m)}% |",
        "",
        f"- Máxima em 12 meses: R$ {formatar_numero(ultimo_ano.max(), 4)} "
        f"em {formatar_data(ultimo_ano.idxmax())}.",
        f"- Mínima em 12 meses: R$ {formatar_numero(ultimo_ano.min(), 4)} "
        f"em {formatar_data(ultimo_ano.idxmin())}.",
        f"- Desde {formatar_data(dolar.index[0])}, o dólar variou mais de {limite}% "
        f"(sexta contra sexta) em {semanas_alerta} de {semanas_total} semanas "
        f"({formatar_numero(semanas_alerta / semanas_total * 100, 1)}%).",
        "",
        "![Dólar nos últimos 12 meses](dolar_12m.png)",
        "",
        "## Selic x IPCA desde 2015",
        "",
        f"- Maior meta Selic do período: {formatar_numero(selic.max())}% a.a., "
        f"atingida pela primeira vez em {formatar_data(selic.idxmax())}.",
        f"- Menor meta Selic do período: {formatar_numero(selic.min())}% a.a., "
        f"atingida pela primeira vez em {formatar_data(selic.idxmin())}.",
        f"- Pico do IPCA em 12 meses: {formatar_numero(ipca_12m.max())}% "
        f"em {formatar_mes(ipca_12m.idxmax())}.",
        f"- Menor IPCA em 12 meses: {formatar_numero(ipca_12m.min())}% "
        f"em {formatar_mes(ipca_12m.idxmin())}.",
        "",
        "![Selic x IPCA 12 meses](selic_ipca.png)",
        "",
        "Séries SGS: 1 (dólar PTAX venda), 432 (meta Selic), 433 (IPCA mensal).",
        "",
    ]
    return "\n".join(linhas)


def gerar_relatorio(conexao: sqlite3.Connection, pasta: Path, hoje: date) -> Path:
    """Lê as séries do banco, salva os gráficos e o relatorio.md na pasta indicada."""
    pasta.mkdir(parents=True, exist_ok=True)
    dolar = carregar_serie(conexao, "dolar")
    selic = carregar_serie(conexao, "selic")
    ipca = carregar_serie(conexao, "ipca")
    ipca_12m = indicadores.ipca_acumulado_12m(ipca)

    grafico_dolar_12m(dolar, pasta / "dolar_12m.png")
    grafico_selic_ipca(selic, ipca_12m, pasta / "selic_ipca.png")

    caminho = pasta / "relatorio.md"
    caminho.write_text(montar_markdown(dolar, selic, ipca, ipca_12m, hoje), encoding="utf-8")
    logger.info("Relatório salvo em %s", caminho)
    return caminho
