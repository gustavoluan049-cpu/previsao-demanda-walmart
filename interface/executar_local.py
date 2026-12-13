"""Abre os resultados preservados sem acessar o Google Cloud ou treinar modelos."""

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


PASTA_INTERFACE = Path(__file__).resolve().parent
RAIZ = PASTA_INTERFACE.parent
ARQUIVOS = {
    "previsoes_proxima_semana.csv": {"Store", "Dept", "Date", "IsHoliday", "Previsao"},
    "previsoes_teste.csv": {"Store", "Dept", "Date", "IsHoliday", "Weekly_Sales", "Previsao"},
    "comparacao_validacao.csv": {"Tipo", "Modelo", "MAE", "RMSE", "WMAE"},
    "metricas_teste.csv": {"Modelo", "MAE", "RMSE", "WMAE"},
}


def preparar_configuracao():
    cfg = json.loads((PASTA_INTERFACE / "config_execucao.json").read_text(encoding="utf-8"))
    pasta = (RAIZ / "resultados_cloud" / cfg["execucao_id"]).resolve()
    if not pasta.is_relative_to(RAIZ.resolve()):
        raise ValueError("O identificador aponta para uma pasta fora do projeto.")
    registro = json.loads((pasta / "registro_execucao.json").read_text(encoding="utf-8"))
    if registro.get("execucao_id") != cfg["execucao_id"]:
        raise ValueError("O registro e a configuração indicam execuções diferentes.")
    if registro.get("modelo_escolhido") != cfg["modelo_escolhido"]:
        raise ValueError("O modelo da configuração difere do registro da execução.")
    contagens = {}
    for nome, colunas in ARQUIVOS.items():
        arquivo = pasta / nome
        with arquivo.open(encoding="utf-8-sig", newline="") as entrada:
            leitor = csv.DictReader(entrada)
            if not colunas.issubset(leitor.fieldnames or []):
                raise ValueError(f"Colunas obrigatórias ausentes em {nome}.")
            contagens[nome] = sum(1 for _ in leitor)
        if contagens[nome] == 0:
            raise ValueError(f"Arquivo vazio: {nome}.")
    cfg["pasta_resultados"] = str(pasta)
    cfg.pop("arquivo_modelos", None)  # A interface consulta os CSV e o JSON.
    return cfg, contagens


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verificar", action="store_true", help="Confere os arquivos sem iniciar o servidor.")
    args = parser.parse_args()
    cfg, contagens = preparar_configuracao()
    print("Execução:", cfg["execucao_id"])
    print("Modelo:", cfg["modelo_escolhido"])
    for nome, quantidade in contagens.items():
        print(f"OK: {nome} — {quantidade} registros")
    if args.verificar:
        print("Verificação concluída. Nenhum servidor foi iniciado.")
        return 0
    with TemporaryDirectory(prefix="tcc-interface-") as temporaria:
        configuracao = Path(temporaria) / "config_execucao.json"
        configuracao.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        ambiente = os.environ.copy()
        ambiente["TCC_CONFIG_PATH"] = str(configuracao)
        print("Abra http://127.0.0.1:8501. Encerre com Ctrl+C.", flush=True)
        comando = [
            sys.executable, "-m", "streamlit", "run", str(PASTA_INTERFACE / "app.py"),
            "--server.address=127.0.0.1", "--server.port=8501",
            "--server.enableCORS=true", "--server.enableXsrfProtection=true",
            "--browser.gatherUsageStats=false",
        ]
        try:
            return subprocess.call(comando, cwd=RAIZ, env=ambiente)
        except KeyboardInterrupt:
            return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        raise SystemExit(1)
