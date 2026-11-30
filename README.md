# Trabalho de Engenharia de Dados — UFS

Trabalho prático da disciplina de Engenharia de Dados (Universidade Federal de
Sergipe), feito por **Gabriel Nascimento Silva**.

O trabalho tem três partes: um CRUD relacional em PostgreSQL, um CRUD em MongoDB
sobre as entidades pedidas para aquela etapa e a integração das duas fontes com
dados abertos da UFS em um esquema estrela, usando Apache Hop para o ETL.

## O que cada parte faz

**Parte 1 — CRUD relacional (PostgreSQL).** Programa de terminal que inclui,
consulta, altera e apaga dados nas tabelas `usuario`, `professor`, `turma` e
`leciona`. As chaves estrangeiras, os tipos `ENUM` e os vetores do script
original são respeitados, e os erros do banco aparecem como mensagem.
Detalhes em [`docs/parte1.md`](docs/parte1.md).

**Parte 2 — CRUD NoSQL (MongoDB).** Cada tabela do script virou uma coleção e
cada linha um documento, com índices únicos para as chaves e validação de
esquema em `esquema.json`. O CRUD manipula as coleções `usuarios`, `estudantes`,
`vinculos` e `cursos`, que são as entidades pedidas para esta etapa, com entrada
JSON no terminal. Detalhes em [`docs/parte2.md`](docs/parte2.md).

**Parte 3 — Integração de dados (Apache Hop → DW).** Um esquema estrela modela
as turmas de graduação: dimensões de departamento, disciplina, professor,
semestre, usuário, estudante e curso, e fatos de turma (matriculados, média,
aprovados com nota ≥ 5 e reprovados), vínculo e matrícula. As fontes são o
PostgreSQL, o MongoDB (incluindo as linhas criadas pelos CRUDs) e os CSVs
públicos de `dados.ufs.br` (unidades, componentes curriculares, docentes e
turmas de 2020 a 2026). Os pipelines gravam com `InsertUpdate` na chave
natural, então rodar o ETL de novo atualiza os dados sem duplicar.
Detalhes em [`docs/parte3.md`](docs/parte3.md).

O roteiro completo da apresentação, com os comandos e os valores a digitar,
está em [`ROTEIRO.md`](ROTEIRO.md).

## Estrutura

```
parte1_relacional/     CRUD do PostgreSQL
parte2_mongodb/        esquema, carga e CRUD do MongoDB
parte3_etl/            projeto Apache Hop (pipelines e workflow)
  csv/                 dados abertos de dados.ufs.br
  pipelines/           um pipeline por tabela do estrela
  workflow/            etl_estrela.hwf (ordem de execução)
sql/                   universidade.sql (base relacional) e estrela.sql (DW)
docs/                  explicação de cada parte
app/                   confere o acesso aos bancos
```

## Como rodar

O trabalho roda na **AWS**: o PostgreSQL fica no **RDS** (os databases
`universidade` e `dw` no mesmo servidor) e o MongoDB em uma instância **EC2**.
Os containers do `docker-compose.yml` existem só para desenvolvimento e teste
fora da nuvem — na AWS não é preciso subir nada.

Pré-requisitos: Python 3, Apache Hop 2.x com o plugin `hop-tech-mongodb` e, para
a configuração inicial do RDS, um cliente `psql`.

### Ambiente na AWS

O `.env` (copiado do `.env.example` por `make env`) guarda as quatro conexões:

| Variável | Destino | Usuário |
| --- | --- | --- |
| `POSTGRES_URL` | RDS, database `universidade` | `professor` |
| `MONGO_URL` | EC2, porta 27017 | sem autenticação |
| `DW_POSTGRES_URL` | RDS, database `dw` | `etl_user`, só `SELECT/INSERT/UPDATE/DELETE` |
| `RESET_POSTGRES_URL` | RDS, database `dw` | administrador, usado só pelo `make reset` (`TRUNCATE`) |

```bash
make setup     # instala as dependências do Python
make check     # confere se o Python acessa os bancos

make postgres  # cria o database dw (se faltar), a base universidade e o esquema estrela
make mongo     # cria as coleções e carrega os dados no MongoDB

make pg-crud    # CRUD da parte 1
make mongo-crud # CRUD da parte 2
make etl        # roda o workflow completo do estrela
```

`make help` lista todos os comandos disponíveis. Para usar o Hop instalado em
outro caminho: `make etl HOP=/caminho/do/hop`.

O `sql/estrela.sql`, a criação do `etl_user` e os `GRANT` do `dw` estão em
[`docs/parte3.md`](docs/parte3.md#na-aws).

### Ambiente local (desenvolvimento)

Sem instância na nuvem, o Compose sobe tudo em containers e o `.env.example` já
aponta para eles:

```bash
make env       # cria o .env com os endereços locais
make setup
make up        # PostgreSQL, MongoDB e DW em containers
make check
```

Portas: PostgreSQL `5433`, DW `5434` e MongoDB `27018`.

## Requisitos atendidos

- CRUD nas tabelas especificadas para cada etapa (`usuario`, `professor`,
  `turma` e `leciona` no PostgreSQL; `usuario`, `estudante`, `vinculo` e `curso`
  no MongoDB), com leitura, inserção, atualização e remoção.
- Banco relacional com todas as tabelas do script `universidade`.
- Modelo NoSQL para as mesmas entidades, com as chaves e os domínios preservados.
- Esquema estrela com as métricas pedidas (matriculados, média, aprovados e
  reprovados) e ETL executável a partir de tabelas vazias.
- Dados de três origens diferentes integrados sem duplicatas.
