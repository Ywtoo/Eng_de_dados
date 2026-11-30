PYTHON ?= python3
HOP ?= $(HOME)/Downloads/hop

.PHONY: help setup env up down reset logs status check postgres mongo dw-db esquema-postgres esquema-mongo carregar-mongo pg-crud mongo-crud compass hop-check hop etl

# Mostra os comandos disponíveis.
help:
	@printf '\nComandos:\n\n'
	@printf '  make help   Mostra esta lista.\n'
	@printf '  make setup  Instala o que o Python precisa.\n'
	@printf '  make env    Cria o arquivo .env para acessar os bancos.\n'
	@printf '  make up     Inicia universidade, MongoDB e DW em containers separados.\n'
	@printf '  make down   Para os containers e apaga os dados locais.\n'
	@printf '  make logs   Mostra as mensagens dos bancos.\n'
	@printf '  make status Mostra se os bancos estão ligados.\n'
	@printf '  make check    Confere se o Python acessa os bancos.\n'
	@printf '  make reset    Recria universidade, recarrega MongoDB e zera o DW.\n'
	@printf '  make postgres Cria e popula o PostgreSQL (universidade + dw).\n'
	@printf '  make dw-db    Cria o database do DW se ele ainda não existir.\n'
	@printf '  make mongo    Cria o esquema e carrega os dados no MongoDB.\n'
	@printf '  make pg-crud  Abre o menu de CRUD do PostgreSQL (parte 1).\n'
	@printf '  make mongo-crud Abre o menu de CRUD do MongoDB.\n'
	@printf '  make compass  Abre o MongoDB Compass com a URL do .env.\n'
	@printf '  make hop-check Confere os endereços que o Hop vai usar.\n'
	@printf '  make hop      Abre o projeto Hop com as conexões do .env.\n'
	@printf '  make etl      Executa o workflow completo (etl_estrela.hwf).\n'
	@printf '\n'

# Instala os pacotes usados pelo Python.
setup:
	$(PYTHON) -m pip install -r requirements.txt

# Cria o arquivo com os endereços locais, se ainda não existir.
env:
	@test -f .env || cp .env.example .env
	@grep -q '^DW_POSTGRES_URL=' .env || grep '^DW_POSTGRES_URL=' .env.example >> .env
	@grep -q '^RESET_POSTGRES_URL=' .env || grep '^RESET_POSTGRES_URL=' .env.example >> .env

# Inicia os bancos. O PostgreSQL carrega o dump na primeira vez.
up:
	docker compose up -d

# Para os bancos e apaga os dados locais.
down:
	docker compose down --volumes

# Reinicia os bancos no estado inicial: recria universidade a partir do
# universidade.sql (some tudo que o CRUD criou), recarrega o MongoDB do
# PostgreSQL e deixa o DW vazio para o ETL ser executado do zero.
reset: env
	$(PYTHON) -c "import os, psycopg, pymongo; from dotenv import load_dotenv; load_dotenv(); psycopg.connect(os.getenv('RESET_POSTGRES_URL') or os.getenv('DW_POSTGRES_URL'), autocommit=True).execute('TRUNCATE fato_matricula, fato_vinculo, fato_turma, dim_curso, dim_estudante, dim_usuario, dim_semestre, dim_professor, dim_disciplina, dim_departamento RESTART IDENTITY CASCADE'); pymongo.MongoClient(os.getenv('MONGO_URL'), serverSelectionTimeoutMS=5000).drop_database('universidade')"
	$(MAKE) postgres
	$(MAKE) mongo

logs:
	docker compose logs -f

status:
	docker compose ps

# Confere se o programa acessa os bancos.
check: env
	$(PYTHON) -m app

postgres: esquema-postgres

mongo: esquema-mongo carregar-mongo

# Cria o database do DW quando ele ainda não existe (precisa de admin).
dw-db: env
	$(PYTHON) -m app.criar_dw

esquema-postgres: env dw-db
	$(PYTHON) -c "import os, pathlib, psycopg; from dotenv import load_dotenv; load_dotenv(); psycopg.connect(os.getenv('POSTGRES_URL'), autocommit=True).execute(pathlib.Path('sql/universidade.sql').read_text()); psycopg.connect(os.getenv('RESET_POSTGRES_URL') or os.getenv('DW_POSTGRES_URL'), autocommit=True).execute(pathlib.Path('sql/estrela.sql').read_text())"

esquema-mongo: env
	$(PYTHON) -m parte2_mongodb.esquema

carregar-mongo: env
	$(PYTHON) -m parte2_mongodb.carregar_dados

pg-crud: env
	$(PYTHON) -m parte1_relacional

mongo-crud: env
	$(PYTHON) -m parte2_mongodb

compass: env
	bash -c 'set -a && source .env && mongodb-compass "$$MONGO_URL" &'

# Confere a configuração compartilhada sem mostrar usuários ou senhas.
hop-check: env
	$(PYTHON) parte3_etl/abrir_hop.py --check

# Abre o Hop herdando as conexões configuradas no .env.
hop: env
	$(PYTHON) parte3_etl/abrir_hop.py --hop "$(HOP)"

# Executa o workflow completo do estrela com as conexões do .env.
etl: env
	$(PYTHON) parte3_etl/abrir_hop.py --run --hop "$(HOP)"
