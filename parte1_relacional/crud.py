"""Inclui, consulta, altera e apaga dados nas tabelas da parte 1.

Tabelas do enunciado: usuário, professor, leciona e turma, no PostgreSQL
(banco universidade, esquema universidade).
"""

import os

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

load_dotenv()

ESQUEMA = "universidade"

# Chave usada no menu para localizar o registro de cada tabela.
CHAVES = {
    "usuario": "cpf",
    "professor": "mat_professor",
    "turma": "id_turma",
    "leciona": "id_turma,mat_professor",
}


def conectar():
    return psycopg.connect(os.getenv("POSTGRES_URL"), autocommit=True, row_factory=dict_row)


def colunas(tabela):
    with conectar() as conexao:
        linhas = conexao.execute(
            "SELECT column_name FROM information_schema.columns"
            " WHERE table_schema = %s AND table_name = %s ORDER BY ordinal_position",
            (ESQUEMA, tabela),
        ).fetchall()
    return [linha["column_name"] for linha in linhas]


def conferir_colunas(tabela, campos):
    """Evita erro de SQL e impede que um nome de coluna vire código."""
    disponiveis = colunas(tabela)
    erradas = [campo for campo in campos if campo not in disponiveis]
    if erradas:
        raise ValueError(
            "Coluna(s) {} não existe(m) em {}. Colunas: {}.".format(
                ", ".join(erradas), tabela, ", ".join(disponiveis)
            )
        )


def condicao(filtro):
    if not filtro:
        raise ValueError("Informe a chave do registro, por exemplo: cpf=123.")
    return " AND ".join(f"{campo} = %s" for campo in filtro), list(filtro.values())


def inserir(tabela, dados):
    conferir_colunas(tabela, dados)
    campos = ", ".join(dados)
    valores = ", ".join(["%s"] * len(dados))
    with conectar() as conexao:
        return conexao.execute(
            f"INSERT INTO {ESQUEMA}.{tabela} ({campos}) VALUES ({valores}) RETURNING *",
            list(dados.values()),
        ).fetchall()


def consultar(tabela, filtro=None, limite=50):
    conferir_colunas(tabela, filtro or {})
    comando = f"SELECT * FROM {ESQUEMA}.{tabela}"
    valores = []
    if filtro:
        onde, valores = condicao(filtro)
        comando += f" WHERE {onde}"
    comando += " ORDER BY 1 LIMIT %s"
    with conectar() as conexao:
        return conexao.execute(comando, [*valores, limite]).fetchall()


def atualizar(tabela, filtro, campos):
    conferir_colunas(tabela, {**filtro, **campos})
    onde, valores_filtro = condicao(filtro)
    atribuicoes = ", ".join(f"{campo} = %s" for campo in campos)
    with conectar() as conexao:
        return conexao.execute(
            f"UPDATE {ESQUEMA}.{tabela} SET {atribuicoes} WHERE {onde} RETURNING *",
            [*campos.values(), *valores_filtro],
        ).fetchall()


def apagar(tabela, filtro):
    conferir_colunas(tabela, filtro)
    onde, valores = condicao(filtro)
    with conectar() as conexao:
        return conexao.execute(
            f"DELETE FROM {ESQUEMA}.{tabela} WHERE {onde} RETURNING *", valores
        ).fetchall()
