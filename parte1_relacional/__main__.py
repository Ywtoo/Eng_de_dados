"""Menu de terminal do CRUD relacional (parte 1)."""

import json

from psycopg import Error as ErroPostgres

from .crud import CHAVES, apagar, atualizar, colunas, consultar, inserir

TABELAS = {"1": "usuario", "2": "professor", "3": "turma", "4": "leciona"}

NOMES = {
    "usuario": "usuário",
    "professor": "professor",
    "turma": "turma",
    "leciona": "leciona (turma × professor)",
}


def ler_campos(mensagem):
    """Lê coluna=valor separados por vírgula e devolve um dicionário."""
    texto = input(mensagem).strip()
    campos = {}
    if not texto:
        return campos
    for parte in texto.split(","):
        if "=" not in parte:
            raise ValueError("Use coluna=valor, separando os campos por vírgula.")
        campo, valor = parte.split("=", 1)
        campos[campo.strip()] = valor.strip()
    return campos


def mostrar(linhas):
    if not linhas:
        print("Nenhum registro encontrado.")
        return
    print(json.dumps(linhas, ensure_ascii=False, indent=2, default=str))


def executar():
    while True:
        print("\nPostgreSQL — CRUD (parte 1)")
        print("1. Usuário   2. Professor   3. Turma   4. Leciona   0. Sair")
        escolha = input("Escolha: ").strip()
        if escolha == "0":
            break
        if escolha not in TABELAS:
            print("Opção inválida.")
            continue

        tabela = TABELAS[escolha]
        print(f"{NOMES[tabela]} — colunas: {', '.join(colunas(tabela))}")
        operacao = input("1. Inserir  2. Consultar  3. Atualizar  4. Apagar: ").strip()

        try:
            if operacao == "1":
                mostrar(inserir(tabela, ler_campos("Colunas e valores (coluna=valor,...): ")))

            elif operacao == "2":
                filtro = ler_campos("Filtro (coluna=valor,... ou vazio para listar): ")
                mostrar(consultar(tabela, filtro))

            elif operacao == "3":
                print(f"Chave de {tabela}: {CHAVES[tabela]}")
                filtro = ler_campos("Chave do registro (coluna=valor,...): ")
                campos = ler_campos("Colunas e valores novos (coluna=valor,...): ")
                if not campos:
                    raise ValueError("Informe ao menos um campo para alterar.")
                if set(filtro) & set(campos):
                    raise ValueError("Não altere a chave do registro.")
                mostrar(atualizar(tabela, filtro, campos))

            elif operacao == "4":
                print(f"Chave de {tabela}: {CHAVES[tabela]}")
                filtro = ler_campos("Chave do registro (coluna=valor,...): ")
                mostrar(apagar(tabela, filtro))

            else:
                print("Opção inválida.")

        except (ValueError, ErroPostgres) as erro:
            print(f"Não foi possível concluir: {erro}")


if __name__ == "__main__":
    executar()
