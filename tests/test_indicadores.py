"""Testes dos cálculos: IPCA 12 meses composto, variação do dólar e regra do alerta."""

import pandas as pd
import pytest

from src.indicadores import dolar_em_alerta, ipca_acumulado_12m, juro_real, variacao_percentual

# IPCA mensal de dez/2025 a nov/2026 (SGS 433). O IBGE divulgou 4,82% acumulado em 12 meses.
IPCA_DEZ25_NOV26 = [0.33, 0.33, 0.70, 0.88, 0.67, 0.58, 0.16, 0.07, -0.32, 0.82, 0.14, 0.36]


def serie_mensal(valores: list[float], inicio: str) -> pd.Series:
    """Série com uma data por mês, a partir de `inicio`."""
    return pd.Series(valores, index=pd.date_range(inicio, periods=len(valores), freq="MS"))


def test_ipca_12m_e_composto_e_bate_com_o_ibge():
    acumulado = ipca_acumulado_12m(serie_mensal(IPCA_DEZ25_NOV26, "2025-12-01"))

    assert round(acumulado.iloc[-1], 2) == 4.82
    assert round(sum(IPCA_DEZ25_NOV26), 2) == 4.72  # a soma simples daria um valor errado


def test_ipca_12m_usa_so_os_ultimos_12_meses():
    valores = [10.0] + [1.0] * 12  # o mês de 10% fica fora da janela final
    acumulado = ipca_acumulado_12m(serie_mensal(valores, "2025-11-01"))

    assert len(acumulado) == 2  # só existem duas janelas completas de 12 meses
    assert acumulado.iloc[-1] == pytest.approx((1.01**12 - 1) * 100)  # 12,68%


def test_variacao_usa_ultimo_dia_util_quando_a_data_cai_no_fim_de_semana():
    dolar = pd.Series(
        [5.00, 5.10, 5.50],
        index=pd.to_datetime(["2026-11-20", "2026-11-23", "2026-12-22"]),  # sex, seg, ter
    )
    # 30 dias antes de 22/12 é domingo, 22/11: deve comparar com sexta, 20/11.
    assert variacao_percentual(dolar, 30) == pytest.approx(10.0)


@pytest.mark.parametrize(
    ("variacao", "esperado"),
    [(2.0, False), (2.01, True), (-2.13, True), (-1.99, False), (0.0, False)],
)
def test_alerta_dispara_acima_de_2_porcento_para_cima_ou_para_baixo(variacao, esperado):
    assert dolar_em_alerta(variacao) is esperado


def test_juro_real_pela_equacao_de_fisher():
    # (1,1375 / 1,0482) - 1 = 8,52%, diferente da subtração simples (8,93%)
    assert round(juro_real(13.75, 4.82), 2) == 8.52
