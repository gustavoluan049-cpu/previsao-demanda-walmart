"""Inicia a interface já treinada. Use --guia para ver os passos de reabertura."""
import argparse
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit
from uuid import uuid4
import tomllib

GUIA = """REABRIR O TCC SEM TREINAR NOVAMENTE

1. No Workbench, inicie instance-20261118-112418.
2. Abra o Cloud Shell e obtenha o endereço da prévia desta sessão:
   printf 'https://8501-%s\\n' "$WEB_HOST"
   Copie o endereço exibido.
3. No mesmo Cloud Shell, conecte à instância com o túnel:
   gcloud compute ssh instance-20261118-112418 --project=tcc-previsao-demanda --zone=southamerica-east1-a -- -4 -L 8501:localhost:8501 -o ExitOnForwardFailure=yes
4. No terminal conectado à instância, execute (substitua URL_COPIADA):
   sudo -u jupyter /opt/micromamba/bin/python3 /home/jupyter/tcc_cloud/previsao-demanda-walmart-main/interface/iniciar_interface.py --origem "URL_COPIADA"
5. Mantenha o terminal conectado. Use Web Preview > Alterar porta > 8501.
6. A interface consulta os resultados já gerados. Não é necessário executar
   o notebook de treinamento nem abrir o Jupyter para consultar a interface.
7. Ao terminar, pressione Ctrl+C no terminal que executa a interface.
   Salve qualquer notebook aberto e pare a instância pelo Workbench.
   Fechar abas não desliga a VM; parar a VM não elimina custos de armazenamento.

Se a sessão do Cloud Shell mudar, repita o passo 2. O iniciador atualiza
somente a origem específica permitida, mantém CORS/XSRF e faz backup da
configuração anterior. O acesso por Web Preview é vinculado à conta do usuário;
este fluxo não fornece um link público permanente.

Para apenas verificar arquivos e dependências sem iniciar:
   sudo -u jupyter /opt/micromamba/bin/python3 /home/jupyter/tcc_cloud/previsao-demanda-walmart-main/interface/iniciar_interface.py --origem "URL_COPIADA" --verificar

RESULTADOS E LIMITES
Execução: 20261119T204230Z_9e2aa0af.
Fonte histórica: tcc-previsao-demanda.walmart_dataset.walmart_integrado.
Bucket: gs://tcc-previsao-demanda-storage/experimentos/20261119T204230Z_9e2aa0af/
A interface consulta previsões de uma semana, para 02/11/2012, e o teste histórico.
A seleção de modelos consulta métricas de validação. A previsão final é ExtraTrees.
As métricas finais são retrospectivas; o teste já foi consultado anteriormente.
As vendas são valores monetários da base, não quantidades de produtos.
"""

def validar_origem(valor):
    url = urlsplit(valor)
    try:
        porta = url.port
    except ValueError as erro:
        raise ValueError("Porta inválida no endereço.") from erro
    if (url.scheme != "https" or not url.hostname
        or not url.hostname.endswith(".cloudshell.dev")
        or url.username is not None or url.password is not None
        or porta not in (None, 443) or url.path not in ("", "/")
        or url.query or url.fragment
        or not re.fullmatch(r"[a-z0-9.-]+", url.hostname)):
        raise ValueError("Use a origem HTTPS da prévia do Cloud Shell, sem caminho ou parâmetros.")
    return f"https://{url.hostname}", url.hostname

def toml_valor(valor):
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, str):
        return json.dumps(valor, ensure_ascii=False)
    if isinstance(valor, int):
        return str(valor)
    if isinstance(valor, float) and math.isfinite(valor):
        return repr(valor)
    if isinstance(valor, list):
        return "[" + ", ".join(toml_valor(item) for item in valor) + "]"
    raise ValueError("Configuração server contém um valor não suportado; o arquivo foi preservado.")

def preparar_config(texto, origem, host):
    cfg = tomllib.loads(texto) if texto.strip() else {}
    server = dict(cfg.get("server", {}))
    server.update({
        "address": "127.0.0.1", "port": 8501, "headless": True,
        "enableCORS": True, "enableXsrfProtection": True,
        "corsAllowedOrigins": [origem],
        "allowedHosts": ["localhost", "127.0.0.1", host],
    })
    linhas = texto.splitlines(keepends=True)
    cabecalhos = [(i, re.match(r"^\s*(\[\[?.*?\]\]?)\s*(?:#.*)?$", linha))
                  for i, linha in enumerate(linhas)]
    indices = [i for i, match in cabecalhos if match]
    inicio = next((i for i, match in cabecalhos
                   if match and match.group(1).strip() == "[server]"), None)
    secao = "[server]\n" + "".join(
        f"{chave} = {toml_valor(valor)}\n" for chave, valor in server.items()
    )
    if inicio is None:
        novo = texto.rstrip() + "\n\n" + secao
    else:
        fim = next((i for i in indices if i > inicio), len(linhas))
        novo = "".join(linhas[:inicio]) + secao + "\n" + "".join(linhas[fim:])
    lido = tomllib.loads(novo)
    for chave in cfg:
        if chave != "server" and lido.get(chave) != cfg[chave]:
            raise ValueError("Não foi possível preservar as demais seções.")
    assert lido["server"]["corsAllowedOrigins"] == [origem]
    return novo

def verificar_arquivos(pasta):
    app = pasta / "app.py"
    cfg_arquivo = pasta / "config_execucao.json"
    requisitos = pasta / "requirements_interface.txt"
    for arquivo in [app, cfg_arquivo, requisitos]:
        if not arquivo.is_file():
            raise FileNotFoundError(arquivo)
    cfg = json.loads(cfg_arquivo.read_text(encoding="utf-8"))
    resultados = Path(cfg["pasta_resultados"])
    for nome in ["previsoes_proxima_semana.csv", "previsoes_teste.csv",
                 "comparacao_validacao.csv", "metricas_teste.csv", "registro_execucao.json"]:
        arquivo = resultados / nome
        if not arquivo.is_file() or not arquivo.stat().st_size:
            raise FileNotFoundError(f"Resultado ausente ou vazio: {arquivo}")
    for linha in requisitos.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        nome, esperado = linha.split("==", 1)
        atual = importlib.metadata.version(nome)
        if atual != esperado:
            raise RuntimeError(f"{nome}: instalado {atual}; esperado {esperado}.")
    return app, cfg

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origem", help="Origem HTTPS da prévia do Cloud Shell.")
    parser.add_argument("--verificar", action="store_true", help="Verifica sem alterar ou iniciar.")
    parser.add_argument("--guia", action="store_true", help="Exibe instruções de reabertura.")
    args = parser.parse_args(argv)
    if args.guia:
        print(GUIA)
        return 0
    if not args.origem:
        parser.error("Informe --origem ou use --guia.")
    origem, host = validar_origem(args.origem)
    pasta = Path(__file__).resolve().parent
    app, cfg = verificar_arquivos(pasta)
    config = pasta / ".streamlit" / "config.toml"
    anterior = config.read_text(encoding="utf-8") if config.exists() else ""
    novo = preparar_config(anterior, origem, host)
    if args.verificar:
        print("Arquivos e dependências conferidos.")
        print("Execução:", cfg["execucao_id"])
        print("Origem autorizada no próximo início:", origem)
        print("Verificação concluída. Nenhum arquivo alterado ou servidor iniciado.")
        return 0
    with socket.socket() as conexao:
        if conexao.connect_ex(("127.0.0.1", 8501)) == 0:
            raise RuntimeError("A porta 8501 já está em uso. Pare a interface anterior antes de iniciar.")
    config.parent.mkdir(exist_ok=True)
    if anterior != novo:
        if config.exists():
            identificador = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid4().hex[:6]
            backup = config.with_name("config.toml.bak-" + identificador)
            shutil.copy2(config, backup)
            print("Backup:", backup, flush=True)
        temporario = config.with_name(".config-" + uuid4().hex + ".tmp")
        try:
            temporario.write_text(novo, encoding="utf-8")
            temporario.replace(config)
        finally:
            if temporario.exists():
                temporario.unlink()
    os.chdir(pasta)
    comando = [
        sys.executable, "-m", "streamlit", "run", str(app),
        "--server.address=127.0.0.1", "--server.port=8501",
        "--server.headless=true", "--browser.gatherUsageStats=false",
    ]
    print("Iniciando a interface existente, sem treinamento.", flush=True)
    print("Abra a prévia na porta 8501. Encerre com Ctrl+C.", flush=True)
    os.execv(sys.executable, comando)

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, importlib.metadata.PackageNotFoundError) as erro:
        print(f"ERRO: {erro}", file=sys.stderr)
        raise SystemExit(1)

