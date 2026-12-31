# Monitor de Indicadores Econômicos (API do Banco Central)

[![Testes](https://github.com/FelipeBarboza1990/monitor-indicadores-bcb/actions/workflows/tests.yml/badge.svg)](https://github.com/FelipeBarboza1990/monitor-indicadores-bcb/actions/workflows/tests.yml)

> Coleta automática diária de dólar, Selic e IPCA pela API pública do Banco Central, com histórico em SQLite, relatório em Markdown, gráficos e alerta de variação do dólar.

[![Coleta diária](https://github.com/FelipeBarboza1990/monitor-indicadores-bcb/actions/workflows/coleta_diaria.yml/badge.svg)](https://github.com/FelipeBarboza1990/monitor-indicadores-bcb/actions/workflows/coleta_diaria.yml)

![Selic x IPCA acumulado em 12 meses desde 2015](reports/selic_ipca.png)

**Stack:** Python 3.12 · requests · Pandas · SQLite · Matplotlib · pytest · GitHub Actions
**Status:** concluído; coleta agendada em dias úteis às 19:00 (Brasília) pelo GitHub Actions

---

## Problema

Quem acompanha câmbio, juros e inflação costuma copiar números de sites diferentes, sem histórico guardado e sem saber se a variação da semana foi fora do normal. Este projeto busca os dados direto na fonte oficial (Banco Central), guarda tudo num banco local e gera sozinho, todo dia útil, um relatório com os números do dia e um alerta quando o dólar se mexe mais de 2% na semana.

## Solução

- **Cliente da API** (`src/client_bcb.py`): consulta a API SGS com timeout, nova tentativa com espera crescente (2 s, 4 s) em falhas temporárias e erro claro quando não dá para seguir. A carga inicial é feita em janelas de 5 anos, porque a API limita séries diárias a 10 anos por consulta.
- **Armazenamento incremental** (`src/storage.py`): SQLite com chave primária `(serie, data)` e upsert. Cada execução busca só o que vem depois da última data salva; rodar duas vezes não duplica nada.
- **Cálculos** (`src/indicadores.py`): variação do dólar em 7, 30 e 365 dias, IPCA acumulado em 12 meses (composto), juro real e a regra do alerta de 2%.
- **Relatório** (`src/report.py`): gera [`reports/relatorio.md`](reports/relatorio.md) e dois gráficos PNG.
- **Automação** (`.github/workflows/coleta_diaria.yml`): roda os testes, coleta, gera o relatório e faz commit de `data/` e `reports/` só quando há mudança.

## Dados

| Série | Código SGS | Periodicidade | Unidade | Documentação |
|---|---:|---|---|---|
| Taxa de câmbio livre, dólar americano (venda), PTAX | 1 | diária (dias úteis) | R$/US$ | [Dados Abertos BCB](https://dadosabertos.bcb.gov.br/dataset/1-taxa-de-cambio---livre---dolar-americano-venda---diario) |
| Taxa de juros, meta Selic definida pelo Copom | 432 | diária (todos os dias) | % a.a. | [Dados Abertos BCB](https://dadosabertos.bcb.gov.br/dataset/432-taxa-de-juros---meta-selic-definida-pelo-copom) |
| IPCA, variação mensal | 433 | mensal | % no mês | [SGS, consulta pública de séries](https://www3.bcb.gov.br/sgspub/) |

- **Fonte:** API SGS do Banco Central do Brasil: `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json&dataInicial=dd/mm/aaaa&dataFinal=dd/mm/aaaa`
- **Coleta:** carga inicial feita em 23/12/2026, com histórico desde 01/01/2015.
- **Volume** (em 23/12/2026): 7.521 linhas no total, sendo 3.003 do dólar (02/01/2015 a 22/12/2026), 4.375 da Selic (01/01/2015 a 23/12/2026) e 143 do IPCA (jan/2015 a nov/2026). O banco `data/indicadores.db` tem 444 KB e fica versionado para a automação acumular o histórico.
- **Tratamentos:** datas `dd/mm/aaaa` convertidas para ISO (`aaaa-mm-dd`), valores que chegam como texto (`"5.6635"`) convertidos para número, e datas futuras descartadas (a API publica a meta Selic com datas à frente, até a próxima reunião do Copom).
- **Conferência:** o IPCA acumulado em 12 meses calculado pelo projeto (4,82% até nov/2026) é o mesmo divulgado pelo [IBGE em 11/12/2026](https://agenciadenoticias.ibge.gov.br/agencia-sala-de-imprensa/2013-agencia-de-noticias/releases/49019-ipca-fica-em-0-36-em-novembro).

## Arquitetura

```mermaid
flowchart LR
    A[API SGS do BCB<br/>séries 1, 432, 433] -->|JSON| B[client_bcb.py<br/>timeout, retry, janelas]
    B --> C[storage.py<br/>upsert no SQLite]
    C --> D[(data/indicadores.db)]
    D --> E[indicadores.py<br/>variações, IPCA 12m, alerta]
    E --> F[report.py]
    F --> G[reports/relatorio.md]
    F --> H[reports/*.png]
    I[GitHub Actions<br/>dias úteis 19:00] -->|python -m src.main| B
```

Fluxo de uma execução (`python -m src.main`):

1. Para cada série, lê a última data salva no banco.
2. Pede à API só o período entre o dia seguinte e hoje (na primeira vez, desde 01/01/2015).
3. Grava com upsert: data nova entra, data repetida só atualiza o valor (o IBGE e o BCB às vezes revisam números).
4. Lê as séries do banco com Pandas, calcula os indicadores e gera o relatório e os gráficos.

## Perguntas que o projeto responde

Números da execução de 23/12/2026. O relatório em [`reports/relatorio.md`](reports/relatorio.md) é atualizado pela automação a cada dia útil.

| Pergunta | Resposta |
|---|---|
| Quanto está o dólar? | R$ 5,6635 (PTAX venda de 22/12/2026) |
| Quanto o dólar variou na semana e no mês? | -2,13% em 7 dias e -3,83% em 30 dias |
| O alerta de 2% disparou? | Sim: o dólar caiu 2,13% em 7 dias (de R$ 5,7868 em 15/12 para R$ 5,6635 em 22/12) |
| Qual a Selic atual? | 13,75% a.a. (meta do Copom em 23/12/2026) |
| Qual a inflação em 12 meses? | 4,82% (IPCA de dez/2025 a nov/2026, cálculo composto) |
| Qual o juro real? | 8,52% a.a. (Selic de 13,75% descontada do IPCA de 4,82%) |
| Qual a faixa do dólar no último ano? | Mínima de R$ 4,8973 em 11/05/2026 e máxima de R$ 5,9708 em 23/11/2026 |

![Dólar PTAX nos últimos 12 meses](reports/dolar_12m.png)

## Principais insights

1. **O alerta disparou na semana do relatório.** O dólar caiu 2,13% entre 15/12 e 22/12/2026, depois de bater a máxima de 12 meses (R$ 5,9708) em 23/11/2026. Em um ano, a cotação andou de R$ 4,8973 a R$ 5,9708, uma diferença de 21,9% entre mínima e máxima.
2. **Variação acima de 2% na semana não é rara.** Desde 2015, o dólar variou mais de 2% (fechamento de sexta contra sexta) em 171 de 625 semanas, ou 27,4%. Na prática, o alerta tende a disparar em uma a cada quatro semanas; para avisar só de movimentos fora do comum, o limite teria de ser maior.
3. **A Selic foi de 2% a 15% no período.** A meta chegou a 2,00% a.a. em 06/08/2020 e a 15,00% a.a. em 19/06/2025; em 23/12/2026 estava em 13,75%, já em queda.
4. **O juro real segue alto.** Com a Selic em 13,75% e o IPCA de 12 meses em 4,82%, o juro real é de 8,52% a.a. Em abr/2022, no pico da inflação (12,13% em 12 meses), a Selic estava abaixo do IPCA, como mostra o gráfico do topo.
5. **Somar as taxas mensais erra a inflação.** A soma simples dos 12 IPCAs mensais dá 4,72%; o acumulado correto, composto (produto de `1 + i/100` menos 1), dá 4,82%, igual ao número oficial do IBGE.

## Como executar

Pré-requisito: Python 3.12.

```bash
git clone https://github.com/FelipeBarboza1990/monitor-indicadores-bcb.git
cd monitor-indicadores-bcb
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux/macOS
pip install -r requirements.txt
python -m src.main              # coleta incremental + relatório em reports/
pytest                          # 21 testes, sem acesso à rede
```

O banco já vem com o histórico. Para refazer a carga inicial do zero, apague `data/indicadores.db` e rode `python -m src.main` de novo (são 9 consultas à API e leva alguns segundos).

Execução de verificação feita em 23/12/2026, com o banco apagado:

```text
dolar (SGS 1): 3003 pontos recebidos desde 01/01/2015, 3003 linhas novas, total 3003
selic (SGS 432): 4375 pontos recebidos desde 01/01/2015, 4375 linhas novas, total 4375
ipca (SGS 433): 143 pontos recebidos desde 01/01/2015, 143 linhas novas, total 143
```

Segunda execução logo em seguida (nada duplicado):

```text
dolar (SGS 1): 0 pontos recebidos desde 23/12/2026, 0 linhas novas, total 3003
selic: já atualizada até 23/12/2026
ipca (SGS 433): 1 pontos recebidos desde 02/11/2026, 0 linhas novas, total 143
```

No IPCA, a API devolve o mês de novembro mesmo com a consulta começando em 02/11 (a série mensal é datada no dia 1). O upsert absorve esse retorno sem criar linha nova.

### Automação

O workflow [`coleta_diaria.yml`](.github/workflows/coleta_diaria.yml) roda de segunda a sexta às 22:00 UTC (19:00 em Brasília, depois da divulgação da PTAX) e também pode ser disparado à mão pela aba Actions (`workflow_dispatch`). Ele instala as dependências, roda os testes, executa a coleta e faz commit de `data/` e `reports/` em nome de `github-actions[bot]` só se algo mudou. A permissão de escrita no repositório vem de `permissions: contents: write`, declarada no próprio arquivo.

## Testes

21 testes com `pytest`, sem rede (a chamada HTTP é substituída por mock e o banco é SQLite em memória):

- `tests/test_client_bcb.py`: conversão da resposta da API (data `dd/mm/aaaa`, valor em texto), janelas de consulta sem buracos e dentro do limite de 10 anos, retry após falha de conexão e HTTP 503 com espera de 2 s e 4 s, erro claro depois de 3 tentativas, 404 "sem dados no período" tratado como lista vazia, série inexistente sem retry e descarte de datas futuras da Selic.
- `tests/test_storage.py`: upsert sem duplicar, atualização de valor revisado, mesma data em séries diferentes e coleta incremental (pede à API só o período depois da última data salva; banco vazio começa em 01/01/2015).
- `tests/test_indicadores.py`: IPCA 12 meses composto conferido com o número do IBGE, janela de 12 meses, variação quando a data de comparação cai no fim de semana, regra do alerta (exatamente 2% não dispara; 2,01% e -2,13% disparam) e juro real.

## Estrutura

```
monitor-indicadores-bcb/
├── .github/workflows/coleta_diaria.yml   # agendamento diário no GitHub Actions
├── data/indicadores.db                   # histórico em SQLite (versionado)
├── reports/
│   ├── relatorio.md                      # relatório gerado a cada execução
│   ├── dolar_12m.png                     # dólar nos últimos 12 meses
│   └── selic_ipca.png                    # Selic x IPCA 12 meses desde 2015
├── src/
│   ├── config.py                         # códigos das séries, data inicial, caminhos
│   ├── client_bcb.py                     # cliente da API SGS (timeout, retry, janelas)
│   ├── storage.py                        # SQLite: tabela, upsert, leitura
│   ├── indicadores.py                    # variações, IPCA 12m, juro real, alerta
│   ├── report.py                         # relatório Markdown e gráficos
│   └── main.py                           # ponto de entrada: coleta + relatório
├── tests/                                # testes pytest (sem rede)
├── pytest.ini
├── requirements.txt
└── LICENSE
```

## Próximos passos

- Enviar o alerta do dólar por Telegram ou e-mail, além de registrar no relatório.
- Calibrar o limite do alerta pelo histórico (por exemplo, o percentil 90 da variação semanal), já que 2% dispara em 27,4% das semanas.
- Incluir outras séries do SGS (CDI, IGP-M, euro) só acrescentando o código em `src/config.py`.
- Guardar o histórico dos alertas numa tabela própria para medir quantos foram emitidos por mês.

## Licença

[MIT](LICENSE)

## Autor

**Felipe Barboza** · [LinkedIn](https://www.linkedin.com/in/felipe-barboza) · [GitHub](https://github.com/FelipeBarboza1990) · felipebarboza01@gmail.com
