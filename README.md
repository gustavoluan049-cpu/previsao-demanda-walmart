# Sistema de Previsão de Demanda Utilizando Técnicas de Machine Learning em Ambiente Cloud

**Autores:** Gustavo Luan de Almeida e Leonardo José dos Santos.  
**Instituição:** Unilins — Engenharia da Computação, 2026.

## Objetivo

Estimar as vendas semanais do Walmart por loja e departamento, comparando quatro algoritmos de regressão em um ambiente com BigQuery, Vertex AI Workbench, Cloud Storage e Streamlit. A variável prevista representa o valor monetário das vendas na unidade original da base, não a quantidade de produtos.

## Execução de referência

- Identificador: `20261119T204230Z_9e2aa0af`.
- Notebook principal: [`notebook/analise_dataset_google_cloud.ipynb`](notebook/analise_dataset_google_cloud.ipynb), com código e saídas preservados e três células Markdown revisadas em 13/12/2026.
- Cópia final exportada pelo notebook: `analise_dataset_google_cloud_final.ipynb`.
- Python: `3.12.16`; scikit-learn: `1.8.0`.
- Modelo escolhido: ExtraTrees, pelo menor WMAE de validação entre os quatro candidatos.
- Histórico de vendas até `26/10/2012`; previsão futura para `02/11/2012`.

As bibliotecas e suas versões devem ser instaladas a partir de `requirements_cloud.txt` e `requirements_interface.txt`, preservados na execução de referência. A versão atualmente disponível de um pacote não substitui a versão registrada no experimento.

## Arquivos para disponibilização à banca

Preservar a estrutura do projeto com as pastas `dados`, `notebook`, `interface` e `resultados_cloud`.

| Local | Conteúdo |
| --- | --- |
| `notebook/` | Notebook final executado; notebooks anteriores podem ser identificados como versões históricas. |
| `interface/` | `app.py`, `executar_local.py`, `iniciar_interface.py`, `config_execucao.json`, `requirements_interface.txt` e configuração `.streamlit/config.toml`. |
| `resultados_cloud/20261119T204230Z_9e2aa0af/` | `comparacao_validacao.csv`, `metricas_teste.csv`, `previsoes_teste.csv`, `previsoes_proxima_semana.csv`, `registro_execucao.json` e `requirements_cloud.txt`. |
| `dados/` | Calendário `features.csv`, quando sua redistribuição for permitida; caso contrário, instruções para obtenção na fonte. |

O arquivo `modelos_treinados.joblib` contém dois ajustes do modelo selecionado: um para avaliação no teste e outro sobre o histórico completo para a semana futura. Seu tamanho registrado é 26,27 MB. A interface utiliza os resultados CSV e JSON; não precisa carregar esse arquivo para apresentar as previsões existentes.

## Dados e integração

Fonte: [Walmart Recruiting — Store Sales Forecasting](https://www.kaggle.com/competitions/walmart-recruiting-store-sales-forecasting). Obter os arquivos originais seguindo as condições de acesso e uso da fonte.

O projeto integra `train.csv` e `features.csv` em Python por `Store` e `Date`, utilizando uma junção à esquerda. O indicador de feriado duplicado é conferido antes da remoção da coluna repetida. O resultado integrado é disponibilizado no BigQuery.

Na execução de referência:

- Projeto: `tcc-previsao-demanda`.
- Tabela: `tcc-previsao-demanda.walmart_dataset.walmart_integrado`.
- Leitura: API Python `bigquery.Client.list_rows`, sem consulta SQL nessa etapa.
- Base integrada: 421.570 registros, com 14 colunas.
- Calendário posterior ao histórico: `dados/features.csv`.
- Bucket de preservação: `tcc-previsao-demanda-storage`.

Esses identificadores documentam o ambiente dos autores. Para uma nova execução, configurar recursos próprios ou uma identidade autorizada e ajustar `PROJETO_GCP`, `ID_TABELA_BQ`, `RAIZ_PROJETO` e o bucket no notebook. O acesso ao código não concede acesso ao projeto Google Cloud.

## Atributos e divisão temporal

Os 16 atributos finais são `Store`, `Dept`, `IsHoliday`, `Ano`, `Mes`, `Semana`, `Trimestre`, seis defasagens de vendas (1, 2, 4, 8, 12 e 52 semanas) e três médias móveis (4, 8 e 12 semanas).

As defasagens são buscadas pela combinação de loja, departamento e data exata. As médias usam somente as semanas anteriores à data prevista. Uma semana ausente permanece ausente; não é substituída por uma linha de outra data. Nos pipelines de Random Forest, KNN e ExtraTrees, a imputação pela mediana com indicadores de ausência é ajustada com os dados da etapa de treinamento. HistGradientBoosting utiliza seu tratamento nativo de valores ausentes. KNN também utiliza padronização.

| Etapa | Período | Registros |
| --- | --- | ---: |
| Treino | 05/02/2010 a 11/05/2012 | 350.595 |
| Validação | 18/05/2012 a 03/08/2012 | 35.412 |
| Teste | 10/08/2012 a 26/10/2012 | 35.563 |

## Configuração dos candidatos

Foram utilizadas configurações fixas, sem busca por GridSearchCV ou RandomizedSearchCV. Os demais parâmetros seguem os padrões do scikit-learn 1.8.0; os registros da execução devem ser consultados para os detalhes preservados.

| Algoritmo | Parâmetros explícitos do estimador |
| --- | --- |
| Random Forest | `n_estimators=24`, `max_leaf_nodes=4096`, `max_features=0.6`, `min_samples_leaf=2`, `n_jobs=2`, `random_state=42` |
| KNN | `n_neighbors=15`, `weights="distance"`, `n_jobs=2` |
| HistGradientBoosting | `max_iter=250`, `learning_rate=0.08`, `max_leaf_nodes=31`, `early_stopping=False`, `random_state=42` |
| ExtraTrees | `n_estimators=64`, `max_depth=22`, `max_leaf_nodes=4096`, `min_samples_leaf=2`, `n_jobs=2`, `random_state=42` |

Depois da seleção na validação, o modelo é reajustado com treino e validação para avaliação no teste. Outro ajuste usa todo o histórico disponível para gerar a previsão de 02/11/2012.

## Resultados de referência

| Modelo ou referência no teste | MAE | RMSE | WMAE |
| --- | ---: | ---: | ---: |
| ExtraTrees | 1.210,65 | 2.460,67 | 1.273,22 |
| Semana anterior | 1.596,53 | 3.534,17 | 1.751,07 |
| Mesma semana do ano anterior | 1.849,38 | 3.800,06 | 1.870,86 |

O WMAE utiliza peso 5 nos feriados e 1 nas demais observações. A janela de validação não contém feriados; nela, MAE e WMAE coincidem. Os resultados acima correspondem ao experimento preservado, não a um novo treinamento realizado durante a revisão documental.

## Construção da semana futura

As defasagens e médias móveis para 02/11/2012 utilizam somente vendas históricas até 26/10/2012. Ano, mês, semana ISO e trimestre são calculados a partir da data futura. `IsHoliday` é obtido do calendário por loja e data.

Temperature, Fuel_Price, CPI, Unemployment e MarkDown1–5 não compõem os atributos finais. Seus valores futuros não são necessários para essa previsão.

Foram previstas 2.959 combinações ativas na última semana histórica. Para loja 1 e departamento 12, a previsão registrada é 9.465,47 na unidade monetária da base. Não há venda observada dessa semana no histórico utilizado para calcular um erro futuro.

## Reproduzir o processamento

1. Obter os dados e preparar a tabela integrada e o calendário.
2. Utilizar um ambiente compatível com as versões registradas e instalar as dependências preservadas.
3. Configurar os identificadores e caminhos para o ambiente de execução autorizado.
4. Conferir imports e leitura/validação dos dados antes do treinamento.
5. Executar as células na ordem, preservando a divisão temporal e a engenharia de atributos.
6. Conferir os CSV e o JSON gerados. Cada execução recebe um novo identificador; comparar valores e procedimentos, não exigir o mesmo identificador histórico.
7. As etapas finais de preservação enviam artefatos ao Cloud Storage e exigem um bucket autorizado.

## Consultar a interface sem repetir o treinamento

Os CSV e o registro JSON da execução estão em `resultados_cloud/20261119T204230Z_9e2aa0af/`. A consulta desses resultados é local e não exige conta nem credenciais do Google Cloud.

Utilize Python 3.12. O ambiente original registrou Python 3.12.16; as versões dos pacotes estão preservadas nos arquivos de dependências. Depois de baixar ou clonar este repositório, abra um terminal na sua pasta principal.

No Windows, com o inicializador `py` instalado:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r interface\requirements_interface.txt
.\.venv\Scripts\python.exe interface\executar_local.py --verificar
.\.venv\Scripts\python.exe interface\executar_local.py
```

No Linux ou macOS, com Python 3.12 instalado:

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r interface/requirements_interface.txt
.venv/bin/python interface/executar_local.py --verificar
.venv/bin/python interface/executar_local.py
```

Abra `http://127.0.0.1:8501` e mantenha o terminal aberto. Encerre com Ctrl+C.

`executar_local.py` é um auxiliar acrescentado para a distribuição à banca. Ele verifica os arquivos, cria uma configuração temporária com o caminho absoluto da cópia local e a informa ao `app.py` pela variável `TCC_CONFIG_PATH`. O código original da aplicação e a configuração histórica da VM são preservados. O auxiliar não acessa os serviços Google Cloud nem treina modelos.

As quatro abas são Próxima semana, Histórico, Modelos e Execução. Os filtros consultam registros existentes; a seleção de modelo exibe suas métricas de validação. As previsões históricas e futuras disponíveis são do ExtraTrees selecionado. O gráfico da interface usa o histórico disponível no período de teste, de até 12 semanas. A demonstração gráfica do próprio notebook utiliza uma janela de 16 semanas.

Para reabrir na instância dos autores com Cloud Shell, consultar `interface/GUIA_REABERTURA.txt` ou o guia emitido por `iniciar_interface.py --guia`. Esse procedimento histórico utiliza SSH, a porta 8501 e uma origem HTTPS da sessão atual, com CORS e proteção XSRF habilitados. `interface/.streamlit/config.toml` preserva a origem histórica; o iniciador do Cloud Shell atualiza a origem quando necessário. O auxiliar local é executado a partir da raiz do projeto e usa acesso por localhost.

## Rastreabilidade e limitações

Os artefatos foram preservados sob `experimentos/20261119T204230Z_9e2aa0af/`, com os prefixos `codigo`, `dados`, `interface`, `modelos` e `resultados`. A conferência final do notebook registrou 17 arquivos não vazios. O modelo serializado foi recarregado e suas previsões foram comparadas com as previsões originais.

A avaliação é retrospectiva: o teste já havia sido consultado durante o desenvolvimento. As previsões no teste são de um passo à frente, com histórico real anterior atualizado; não constituem uma previsão de 12 semanas produzida a partir de uma única origem. Não foram calculados intervalos de previsão. Os resultados não representam previsões para o ano de 2026.

Antes da entrega, identificar o commit ou a tag correspondente à monografia e verificar o acesso da banca ao repositório. Para visibilidade privada, os avaliadores precisam de acesso concedido; para visibilidade pública, conferir a leitura sem sessão autenticada. Não incluir senhas, tokens ou chaves privadas nos arquivos publicados.

## Conferência dos artefatos disponibilizados

O manifesto [`docs/artefatos_execucao.json`](docs/artefatos_execucao.json) registra os objetos de origem no Cloud Storage, os caminhos de destino, os tamanhos e os SHA-256 de 13 arquivos recuperados da execução final. As previsões de teste foram conferidas em 35.563 registros; as previsões futuras, em 2.959 combinações. MAE, RMSE e WMAE foram recalculados a partir dos CSV e conferem com o registro histórico, sem novo treinamento. O arquivo `modelos_treinados.joblib` permanece no Cloud Storage e pode ser recriado pelo notebook; não é necessário para consultar os resultados na interface.
