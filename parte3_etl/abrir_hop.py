"""Gera o JSON de ambiente do Hop a partir do .env e abre/executa o projeto."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parent.parent
PROJETO = Path(__file__).resolve().parent


def main():
    load_dotenv(RAIZ / ".env")
    urls = {
        "UNIVERSIDADE": os.getenv("POSTGRES_URL"),
        "DW": os.getenv("DW_POSTGRES_URL"),
        "MONGO": os.getenv("MONGO_URL"),
    }

    variaveis = {}
    for nome, url in urls.items():
        u = urlparse(url)
        p = f"HOP_{nome}_"
        variaveis[p + "HOST"] = u.hostname
        variaveis[p + "PORT"] = str(u.port or (27017 if nome == "MONGO" else 5432))
        variaveis[p + "USER"] = unquote(u.username or "")
        variaveis[p + "PASSWORD"] = unquote(u.password or "")
        if nome == "MONGO":
            variaveis[p + "AUTH_DATABASE"] = parse_qs(u.query).get("authSource", ["admin"])[0]

    ambiente = Path(tempfile.gettempdir()) / "hop-env-parte3.json"
    ambiente.write_text(json.dumps({
        "variables": [{"name": k, "value": v} for k, v in variaveis.items()]
    }, indent=2))

    if "--check" in sys.argv:
        print(f"JSON gerado em {ambiente}")
        return 0

    hop = Path(sys.argv[sys.argv.index("--hop") + 1]).resolve()
    pasta_hop = hop if hop.is_dir() else hop.parent
    workflow = PROJETO / "workflow" / "etl_estrela.hwf"
    cfg = [f"--project-locations=Parte3={PROJETO}", f"--environment-config-files={ambiente}"]

    if "--run" in sys.argv:
        cmd = [str(pasta_hop / "hop-run.sh"), "-j", "Parte3", "-f", str(workflow), "-r", "local", "-l", "BASIC", *cfg]
    else:
        cmd = [str(pasta_hop / "hop"), *cfg, "--project=Parte3", "gui", f"--file={workflow}"]

    return subprocess.call(cmd, cwd=PROJETO, env={**os.environ, **variaveis})


if __name__ == "__main__":
    raise SystemExit(main())
