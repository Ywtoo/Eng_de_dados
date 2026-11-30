import json
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv()

nome_banco = os.getenv("MONGO_DATABASE", "universidade")
cliente = MongoClient(os.getenv("MONGO_URL"))
banco = cliente[nome_banco]

with open(Path(__file__).with_name("esquema.json"), encoding="utf-8") as arquivo:
    esquemas = json.load(arquivo)


def campos_de_data(nome_colecao):
    propriedades = esquemas.get(nome_colecao, {}).get("$jsonSchema", {}).get("properties", {})
    campos = set()
    for campo, regra in propriedades.items():
        tipos = regra.get("bsonType")
        tipos = tipos if isinstance(tipos, list) else [tipos]
        if "date" in tipos:
            campos.add(campo)
    return campos


def converter_datas(nome_colecao, documento):
    convertido = dict(documento)
    for campo in campos_de_data(nome_colecao) & convertido.keys():
        valor = convertido[campo]
        if isinstance(valor, str) and valor:
            try:
                convertido[campo] = datetime.fromisoformat(valor)
            except ValueError:
                raise ValueError(
                    f"Data inválida em {campo}: use o formato AAAA-MM-DD."
                ) from None
    return convertido


def inserir_documento(nome_colecao, documento):
    return banco[nome_colecao].insert_one(converter_datas(nome_colecao, documento))


def salvar_documento(nome_colecao, documento, filtro):
    return banco[nome_colecao].update_one(filtro, {"$set": documento}, upsert=True)


def consultar_documentos(nome_colecao, filtro=None):
    return list(banco[nome_colecao].find(filtro or {}))


def atualizar_documento(nome_colecao, filtro, campos):
    return banco[nome_colecao].update_one(
        filtro, {"$set": converter_datas(nome_colecao, campos)}
    )


def apagar_documento(nome_colecao, filtro):
    return banco[nome_colecao].delete_one(filtro)
