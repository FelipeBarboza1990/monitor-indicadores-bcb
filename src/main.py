"""Ponto de entrada: coleta incremental das séries e geração do relatório.

Uso: python -m src.main
"""

import logging
import sqlite3
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from src import client_bcb, storage
from src.config import CAMINHO_BANCO, DATA_INICIAL, PASTA_RELATORIOS, SERIES
from src.report import gerar_relatorio

logger = logging.getLogger(__name__)


def coletar_serie(conexao: sqlite3.Connection, nome: str, codigo: int, hoje: date) -> int:
    """Busca só o que vem depois da última data salva e grava no banco. Retorna linhas novas."""
    ultima = storage.ultima_data(conexao, nome)
    inicio = ultima + timedelta(days=1) if ultima else DATA_INICIAL
    if inicio > hoje:
        logger.info("%s: já atualizada até %s", nome, ultima.strftime("%d/%m/%Y"))
        return 0
    pontos = client_bcb.buscar_serie(codigo, inicio, hoje)
    novas = storage.salvar_pontos(conexao, nome, pontos)
    logger.info("%s (SGS %d): %d pontos recebidos desde %s, %d linhas novas, total %d",
                nome, codigo, len(pontos), inicio.strftime("%d/%m/%Y"), novas,
                storage.contar_linhas(conexao, nome))
    return novas


def main() -> None:
    """Executa a coleta das três séries e gera o relatório."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()  # o runner do GitHub usa UTC
    conexao = storage.conectar(CAMINHO_BANCO)
    try:
        for nome, codigo in SERIES.items():
            coletar_serie(conexao, nome, codigo, hoje)
        gerar_relatorio(conexao, PASTA_RELATORIOS, hoje)
    finally:
        conexao.close()


if __name__ == "__main__":
    main()
