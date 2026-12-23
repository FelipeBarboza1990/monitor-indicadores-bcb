"""Cálculos sobre as séries: variações, IPCA acumulado, juro real e regra de alerta."""

import pandas as pd

LIMITE_ALERTA_DOLAR = 2.0  # % de variação em 7 dias


def variacao_percentual(serie: pd.Series, dias: int) -> float:
    """Variação % entre o último valor e o valor de `dias` dias corridos antes.

    Se a data de comparação cair em fim de semana ou feriado, usa o último
    valor disponível até ela (pd.Series.asof).
    """
    ultima_data = serie.index[-1]
    valor_anterior = serie.asof(ultima_data - pd.Timedelta(days=dias))
    return (serie.iloc[-1] / valor_anterior - 1) * 100


def ipca_acumulado_12m(ipca_mensal: pd.Series) -> pd.Series:
    """IPCA acumulado em 12 meses, composto: produto de (1 + i/100) dos últimos 12 meses - 1."""
    fatores = 1 + ipca_mensal / 100
    acumulado = fatores.rolling(12).apply(lambda janela: janela.prod(), raw=True) - 1
    return (acumulado * 100).dropna()


def juro_real(selic: float, inflacao: float) -> float:
    """Juro real pela equação de Fisher: (1 + Selic) / (1 + inflação) - 1, em %."""
    return ((1 + selic / 100) / (1 + inflacao / 100) - 1) * 100


def dolar_em_alerta(variacao_7d: float, limite: float = LIMITE_ALERTA_DOLAR) -> bool:
    """True quando o dólar subiu ou caiu mais que `limite`% na semana."""
    return abs(variacao_7d) > limite


def semanas_acima_do_limite(dolar: pd.Series, limite: float = LIMITE_ALERTA_DOLAR) -> tuple[int, int]:
    """Conta as semanas (fechamento de sexta a sexta) com variação acima do limite.

    Retorna (semanas acima do limite, total de semanas comparadas).
    """
    fechamento_semanal = dolar.resample("W-FRI").last()
    variacao = (fechamento_semanal.pct_change() * 100).dropna()
    return int((variacao.abs() > limite).sum()), len(variacao)
