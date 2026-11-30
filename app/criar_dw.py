"""Cria o database do DW no servidor configurado, caso ele ainda não exista.

O `sql/estrela.sql` só cria as tabelas, porque o programa precisa de um
database existente para se conectar. Este script tenta conectar no database
do `DW_POSTGRES_URL`; se ele não existir, conecta no banco de manutenção
(`postgres`) do mesmo servidor e o cria. Assim o alvo funciona tanto com o
administrador quanto com o usuário do ETL (que não tem `CREATEDB`).
"""

import os

import psycopg
from dotenv import load_dotenv
from urllib.parse import urlsplit, urlunsplit

load_dotenv()


def main():
    url = os.getenv("DW_POSTGRES_URL")
    if not url:
        print("Defina DW_POSTGRES_URL no .env.")
        return 1

    partes = urlsplit(url)
    banco = partes.path.lstrip("/")

    try:
        psycopg.connect(url, connect_timeout=10).close()
        print(f"Database {banco} já existe.")
        return 0
    except psycopg.OperationalError as erro:
        if "does not exist" not in str(erro):
            print(
                f"Não foi possível conectar em {partes.hostname}:{partes.port or 5432} "
                f"({str(erro).strip().splitlines()[0]})"
            )
            return 1

    manutencao = urlunsplit(partes._replace(path="/postgres"))
    try:
        with psycopg.connect(manutencao, autocommit=True, connect_timeout=10) as conexao:
            conexao.execute(f'CREATE DATABASE "{banco}"')
            print(f"Database {banco} criado.")
            return 0
    except psycopg.errors.InsufficientPrivilege:
        print(
            f"Sem permissão para criar o database {banco}. "
            "Use o usuário administrador do servidor ou crie à mão: "
            f'CREATE DATABASE "{banco}";'
        )
        return 1
    except psycopg.OperationalError as erro:
        print(f"Não foi possível conectar em {partes.hostname}: {erro}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
