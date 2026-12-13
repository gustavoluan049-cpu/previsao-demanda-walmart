"""Interface de consulta dos resultados do TCC, sem novo treinamento."""
import json
import os
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st


def numero(valor):
    return f"{float(valor):,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")


@st.cache_data(show_spinner=False)
def ler_csv(caminho, modificado_ns, datas=()):
    return pd.read_csv(caminho, parse_dates=list(datas))


def carregar():
    configuracao = Path(os.environ.get(
        "TCC_CONFIG_PATH",
        str(Path(__file__).resolve().parent / "config_execucao.json"),
    ))
    cfg = json.loads(configuracao.read_text(encoding="utf-8"))
    pasta = Path(cfg["pasta_resultados"])
    nomes = {
        "futuro": ("previsoes_proxima_semana.csv", ("Date",)),
        "teste": ("previsoes_teste.csv", ("Date",)),
        "validacao": ("comparacao_validacao.csv", ()),
        "metricas": ("metricas_teste.csv", ()),
    }
    tabelas = {}
    for chave, (nome, datas) in nomes.items():
        caminho = pasta / nome
        tabelas[chave] = ler_csv(str(caminho), caminho.stat().st_mtime_ns, datas)
    registro = json.loads((pasta / "registro_execucao.json").read_text(encoding="utf-8"))
    if registro.get("execucao_id", cfg["execucao_id"]) != cfg["execucao_id"]:
        raise ValueError("O registro e a configuração apontam para execuções diferentes.")
    for chave in ["futuro", "teste"]:
        if tabelas[chave].empty:
            raise ValueError(f"A tabela {chave} está vazia.")
        colunas = ["Store", "Dept", "Date", "Previsao"]
        if tabelas[chave][colunas].isna().any().any():
            raise ValueError(f"Há chaves ou previsões ausentes em {chave}.")
        if tabelas[chave].duplicated(["Store", "Dept", "Date"]).any():
            raise ValueError(f"Há previsões duplicadas em {chave}.")
    return cfg, registro, tabelas


def metricas_recorte(dados):
    if dados.empty:
        raise ValueError("O recorte não contém registros.")
    real = dados["Weekly_Sales"].to_numpy(dtype=float)
    previsto = dados["Previsao"].to_numpy(dtype=float)
    if not np.isfinite(real).all() or not np.isfinite(previsto).all():
        raise ValueError("O recorte contém valores não finitos.")
    feriado = dados["IsHoliday"]
    if not pd.api.types.is_bool_dtype(feriado):
        raise TypeError("IsHoliday deve conter booleanos.")
    erro = np.abs(real - previsto)
    return {
        "MAE": float(erro.mean()),
        "RMSE": float(np.sqrt(np.mean((real - previsto) ** 2))),
        "WMAE": float(np.average(erro, weights=np.where(feriado, 5, 1))),
    }


def escolher_serie(dados, chave):
    lojas = sorted(int(x) for x in dados["Store"].unique())
    col1, col2 = st.columns(2)
    with col1:
        loja = st.selectbox("Loja", lojas, key=f"{chave}_loja")
    departamentos = sorted(
        int(x) for x in dados.loc[dados["Store"].eq(loja), "Dept"].unique()
    )
    with col2:
        departamento = st.selectbox(
            "Departamento", departamentos,
            index=departamentos.index(12) if 12 in departamentos else 0,
            key=f"{chave}_departamento",
        )
    return loja, departamento


def baixar(dados, nome, chave):
    st.download_button(
        "Baixar CSV deste recorte",
        data=dados.to_csv(index=False).encode("utf-8-sig"),
        file_name=nome, mime="text/csv", key=chave,
    )


def desenhar(dados, futuro=None):
    dados = dados.sort_values("Date")
    fig, ax = plt.subplots(figsize=(11, 4))
    if not dados.empty:
        ax.plot(dados["Date"], dados["Weekly_Sales"], marker="o",
                color="#164e63", label="Vendas observadas")
    if futuro is None:
        ax.plot(dados["Date"], dados["Previsao"], marker="o",
                color="#e87524", label="Previsões no teste")
    else:
        linha = futuro.iloc[0]
        if not dados.empty:
            anterior = dados.iloc[-1]
            ax.plot([anterior["Date"], linha["Date"]],
                    [anterior["Weekly_Sales"], linha["Previsao"]],
                    linestyle="--", color="#e87524")
        ax.scatter([linha["Date"]], [linha["Previsao"]], color="#e87524",
                   s=85, zorder=5, label="Próxima semana")
    ax.set_xlabel("Semana")
    ax.set_ylabel("Vendas — unidade monetária da base")
    ax.grid(alpha=0.18)
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def tela_futuro(cfg, tabelas):
    futuro, teste = tabelas["futuro"], tabelas["teste"]
    st.subheader("Previsão da próxima semana")
    st.caption(
        "Consulta das previsões já geradas pelo modelo final. "
        "São exibidas as combinações ativas na última semana do histórico."
    )
    loja, departamento = escolher_serie(futuro, "futuro")
    serie = futuro.loc[futuro["Store"].eq(loja) & futuro["Dept"].eq(departamento)]
    datas = sorted(serie["Date"].unique())
    data = st.selectbox(
        "Semana prevista disponível", datas,
        format_func=lambda x: pd.Timestamp(x).strftime("%d/%m/%Y"),
        key="futuro_data",
    )
    selecionada = serie.loc[serie["Date"].eq(data)].copy()
    linha = selecionada.iloc[0]
    a, b, c = st.columns(3)
    a.metric("Previsão de vendas", numero(linha["Previsao"]))
    b.metric("Semana prevista", pd.Timestamp(data).strftime("%d/%m/%Y"))
    c.metric("Modelo final", cfg["modelo_escolhido"])
    st.caption("O valor representa vendas monetárias; não é quantidade de produtos.")
    historico = teste.loc[
        teste["Store"].eq(loja) & teste["Dept"].eq(departamento)
    ].sort_values("Date")
    st.caption("A linha histórica abaixo mostra as semanas disponíveis no período de teste.")
    desenhar(historico, selecionada)
    st.dataframe(selecionada.reset_index(drop=True), hide_index=True)
    baixar(selecionada, f"previsao_loja_{loja}_depto_{departamento}.csv", "baixar_futuro")


def tela_historico(tabelas):
    teste = tabelas["teste"]
    st.subheader("Avaliação no histórico")
    st.caption(
        "Previsões de um passo com vendas reais anteriores atualizadas. "
        "O filtro de datas consulta o teste; não gera previsões para datas arbitrárias."
    )
    loja, departamento = escolher_serie(teste, "historico")
    inicio, fim = teste["Date"].min().date(), teste["Date"].max().date()
    intervalo = st.date_input(
        "Período do teste", value=(inicio, fim),
        min_value=inicio, max_value=fim, key="historico_datas",
    )
    if not isinstance(intervalo, (tuple, list)) or len(intervalo) != 2:
        st.info("Selecione a data inicial e a data final.")
        return
    inicio_selecionado, fim_selecionado = map(pd.Timestamp, intervalo)
    recorte = teste.loc[
        teste["Store"].eq(loja)
        & teste["Dept"].eq(departamento)
        & teste["Date"].between(inicio_selecionado, fim_selecionado)
    ].sort_values("Date")
    if recorte.empty:
        st.info("Não há registros para essa combinação no período selecionado.")
        return
    medidas = metricas_recorte(recorte)
    a, b, c = st.columns(3)
    a.metric("MAE do recorte", numero(medidas["MAE"]))
    b.metric("RMSE do recorte", numero(medidas["RMSE"]))
    c.metric("WMAE do recorte", numero(medidas["WMAE"]))
    desenhar(recorte)
    st.dataframe(recorte.reset_index(drop=True), hide_index=True)
    baixar(recorte, f"avaliacao_loja_{loja}_depto_{departamento}.csv", "baixar_historico")


def tela_comparacao(cfg, tabelas):
    st.subheader("Comparação na validação")
    validacao = tabelas["validacao"].sort_values("WMAE")
    st.write("Critério de seleção: menor WMAE entre os quatro modelos de Machine Learning.")
    st.dataframe(validacao.round(2), hide_index=True)
    modelos = validacao.loc[validacao["Tipo"].eq("Machine Learning"), "Modelo"].tolist()
    nome = st.selectbox("Consultar um modelo comparado", modelos, key="comparacao_modelo")
    linha = validacao.loc[validacao["Modelo"].eq(nome)].iloc[0]
    a, b, c = st.columns(3)
    a.metric("MAE na validação", numero(linha["MAE"]))
    b.metric("RMSE na validação", numero(linha["RMSE"]))
    c.metric("WMAE na validação", numero(linha["WMAE"]))
    st.caption(
        "Esta seleção consulta as métricas da validação. As previsões disponíveis "
        f"nas outras abas são do modelo final {cfg['modelo_escolhido']}."
    )
    st.subheader("Avaliação final no teste")
    st.dataframe(tabelas["metricas"].round(2), hide_index=True)
    st.caption(
        "WMAE usa peso 5 nos feriados. MAE e WMAE coincidem quando "
        "não há feriados no recorte. O teste foi consultado no experimento "
        "inicial: os resultados são uma avaliação retrospectiva."
    )
    baixar(validacao, "comparacao_validacao.csv", "baixar_comparacao")


def main():
    st.set_page_config(page_title="Previsão de demanda Walmart", page_icon="📈", layout="wide")
    st.title("Previsão de demanda Walmart")
    st.caption("TCC • Machine Learning em ambiente cloud")
    try:
        cfg, registro, tabelas = carregar()
    except Exception as erro:
        st.error(f"Não foi possível carregar os resultados: {erro}")
        st.info("Confira config_execucao.json e os arquivos da execução na instância.")
        st.stop()
        return
    st.info(
        "Demonstração com dados históricos: vendas até 26/10/2012 e previsão "
        "da próxima semana para 02/11/2012. Não se trata de previsão para 2026."
    )
    a, b, c = st.columns(3)
    for coluna, nome in zip([a, b, c], ["MAE", "RMSE", "WMAE"]):
        coluna.metric(f"{nome} final — {cfg['modelo_escolhido']}",
                      numero(registro["metricas_teste"][nome]))
    abas = st.tabs(["Próxima semana", "Histórico", "Modelos", "Execução"])
    with abas[0]:
        tela_futuro(cfg, tabelas)
    with abas[1]:
        tela_historico(tabelas)
    with abas[2]:
        tela_comparacao(cfg, tabelas)
    with abas[3]:
        st.subheader("Registro da execução")
        st.write("Projeto:", cfg["projeto"])
        st.write("Identificador:", cfg["execucao_id"])
        st.write("Modelo final:", cfg["modelo_escolhido"])
        st.write("Combinações com previsão:", len(tabelas["futuro"]))
        st.write("Origem dos dados:", registro.get(
            "origem_dados", f"{cfg['projeto']}.walmart_dataset.walmart_integrado"
        ))
        st.write("Resultados armazenados em:")
        st.code(f"gs://{cfg['bucket']}/experimentos/{cfg['execucao_id']}/")
        with st.expander("Períodos, métricas, parâmetros e versões"):
            st.json(registro)
        st.caption(
            "A interface consulta os arquivos desta execução na instância. "
            "O notebook realiza o treinamento e o envio dos artefatos ao Cloud Storage."
        )


if __name__ == "__main__":
    main()

