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

## Links de entrega

- **Vídeo dos CRUDs PostgreSQL e MongoDB:** [assistir no YouTube](https://youtu.be/A8dbaYjrdPs).
- **Relatório do mapeamento MongoDB:** [`docs/parte2.md`](docs/parte2.md), com a explicação das 16 coleções.
- **Definições dos esquemas e validadores:** [`parte2_mongodb/esquema.json`](parte2_mongodb/esquema.json).

## Relatório técnico

### 1. Pesquisa e escolha do NoSQL

#### 1.1 Comparação entre os modelos

Os bancos NoSQL trocam o modelo relacional por quatro famílias principais. Elas
não são equivalentes: cada uma resolve um tipo de acesso.

| Modelo | Unidade de dados | Implementações | Ponto forte | Por que não foi escolhido |
| --- | --- | --- | --- | --- |
| **Documento** | documento JSON/BSON | MongoDB, CouchDB, Firestore | guarda o registro inteiro com aninhamento e listas; consulta por qualquer campo | — |
| **Chave-valor** | par chave → valor opaco | Redis, DynamoDB, Riak | latência mínima para busca exata por chave | não consulta por atributo interno nem filtra por nome, turno ou semestre |
| **Coluna larga** | linha com colunas agrupadas em famílias | Cassandra, HBase, Bigtable | escrita e leitura em escala por partição | exige projetar as consultas antes; agregações e junções ficam a cargo da aplicação |
| **Grafo** | nó + aresta | Neo4j, Neptune | travessias de muitos saltos com custo baixo | as relações do domínio têm um nível (usuário → estudante → vínculo → curso); não há travessia longa a otimizar |

A escolha não é "o banco sem esquema": o modelo de dados importa tanto quanto no
relacional, apenas declarado de outra forma.

#### 1.2 Justificativa do MongoDB

O domínio é formado por registros autocontidos, com campos de tamanho variável:
`usuario.email` e `usuario.telefone` são vetores, `turma` agrupa número, ano e
semestre, e as datas são valores reais, não texto. O modelo de documento
representa isso sem tabela auxiliar nem coluna serializada, e continua
permitindo consultas por qualquer atributo (`{"status":"Ativo"}`), índices
únicos e agregação — coisas que a chave-valor pura não oferece.

Completa a decisão o que o trabalho precisava operacionalmente:

- **MQL e índices únicos** cobrem as restrições que no relacional vêm de `PRIMARY
  KEY`, `UNIQUE` e `CHECK`;
- **validação declarada** por `$jsonSchema` no próprio servidor, em vez de
  confiar que o programa sempre envia o documento correto;
- **driver oficial** (`pymongo`) e **Compass** para inspecionar as coleções na
  apresentação;
- **disponibilidade na AWS**, tanto como serviço gerenciado quanto em instância
  própria, que é o formato usado aqui (EC2).

#### 1.3 Método de mapeamento do relacional para documentos

O mapeamento é direto e auditável: **uma tabela vira uma coleção e uma linha vira
um documento**. As chaves que ligam as tabelas continuam como campos, agora
referenciando documentos de outra coleção.

| Relacional | MongoDB |
| --- | --- |
| tabela | coleção |
| linha | documento BSON |
| `PRIMARY KEY` / `UNIQUE` | índice único (simples ou composto) |
| `FOREIGN KEY` | campo com o valor da chave, validado na aplicação |
| `ENUM` | `enum` dentro do `$jsonSchema` |
| `VARCHAR[]` | array BSON de strings |
| `DATE` | BSON `date` |
| `NUMERIC` do CPF | string de 13 caracteres (preserva zeros à esquerda) |

Exemplo, um usuário e o estudante que o referencia:

```json
// usuarios
{ "cpf": "20230001234", "nome": "Maria Silva",
  "email": ["maria@ufs.br"], "login": "maria.silva" }

// estudantes
{ "mat_estudante": "2023001", "cpf": "20230001234" }
```

O método escolhido foi **referenciar**, não embutir. Usuário, estudante, curso e
vínculo são consultados e alterados de forma independente no CRUD e
reaproveitados no ETL; embutir o curso dentro de cada vínculo repetiria o nome do
curso em vários documentos e criaria anomalia de atualização — mudar o nome do
curso obrigaria a varrer todos os vínculos. A referência por chave elimina essa
repetição ao custo de uma verificação na aplicação, tratada no item 2.3.

### 2. Garantias de restrição no NoSQL

#### 2.1 Chaves primárias e únicas (índices `unique`)

`parte2_mongodb/esquema.py` cria os índices ao aplicar o esquema. Onde o campo é
opcional no documento, o índice é parcial, para não repetir a ausência do valor:

```python
banco["usuarios"].create_index([("cpf", 1)], unique=True)
banco["usuarios"].create_index(
    [("login", 1)], unique=True,
    partialFilterExpression={"login": {"$type": "string"}},
)
banco["semestres"].create_index([("ano", 1), ("semestre", 1)], unique=True)
```

| Coleção | Índice único | Corresponde a |
| --- | --- | --- |
| `usuarios` | `cpf`; `login` (parcial) | `pk_usuario`; `usuario.login UNIQUE` |
| `professores` | `mat_professor`; `cpf` (parcial) | `pk_professor`; `professor.cpf UNIQUE` |
| `estudantes` | `mat_estudante`; `cpf` (parcial) | `pk_estudante`; `estudante.cpf UNIQUE` |
| `vinculos` | `idvinculo` | `pk_vinculo` (sem composto: a mesma pessoa pode ter vários vínculos) |
| `semestres` | `ano` + `semestre` | `pk_semestre` |
| `cursas` | `mat_estudante` + `id_turma` | `pk_cursa` |
| `lecionas` | `id_turma` + `mat_professor` | `pk_leciona` |
| `turmas` | `id_turma`; `cod_disc` + `numero` + `semestre` + `ano` (parcial) | `pk_turma`; chave natural de turma |

Efeito observado ao tentar repetir um CPF:

```text
Não foi possível concluir: E11000 duplicate key error collection:
universidade.usuarios index: cpf_1 dup key: { cpf: "77777777777" }
```

#### 2.2 Domínio e `NOT NULL` (`$jsonSchema`)

O validador de cada coleção é declarado em `esquema.json` e aplicado pelo
servidor (`create_collection`/`collMod` com `validator`), então vale para
qualquer cliente, não só para o Python do trabalho. Ele cobre o que no relacional
seria `NOT NULL`, `CHECK` de domínio, tamanho e tipo:

```json
"usuarios": {
  "$jsonSchema": {
    "bsonType": "object",
    "required": ["cpf", "nome"],
    "properties": {
      "cpf":   { "bsonType": "string", "maxLength": 13 },
      "nome":  { "bsonType": "string", "maxLength": 100 },
      "email": { "bsonType": ["array", "null"], "items": { "bsonType": "string" } }
    }
  }
}
```

O mesmo recurso reproduz os `ENUM`: em `vinculos.status`, `enum: ["Ativo",
"Cancelada", "Formando", "Graduado", null]`; em `professores`, `formacao` e
`tipo_jornada_trabalho` têm listas fechadas equivalentes às do PostgreSQL.

Efeito observado ao inserir usuário sem o nome:

```text
Não foi possível concluir: Document failed validation, full error:
{'code': 121, 'errmsg': 'Document failed validation',
 'errInfo': {'schemaRulesNotSatisfied': [{'operatorName': 'required',
 'specifiedAs': {'required': ['cpf', 'nome']}, 'missingProperties': ['nome']}]}}
```

#### 2.3 Integridade referencial (validação na aplicação)

O MongoDB não tem `FOREIGN KEY`, então a integridade é garantida em
`parte2_mongodb/validacoes.py`, chamado pelo CRUD antes de cada gravação:

- `validar_referencias` recusa inserir ou alterar `estudantes` cujo `cpf` não
exista em `usuarios`, e `vinculos` cujo `mat_estudante` ou `curso` não exista;
- `impedir_exclusao_com_referencias` recusa apagar `usuarios` que ainda tenham
estudante ou professor, `estudantes` com vínculo, plano ou turma, e `cursos` com
vínculo — o mesmo comportamento `ON DELETE RESTRICT` do script relacional.

Efeito observado ao inserir vínculo com estudante inexistente:

```text
Não foi possível concluir: Esse estudante não existe.
```

A limitação é explícita: a checagem acontece no cliente, antes da escrita, e não
dentro de uma transação de vários documentos. Entre a verificação e o `insert`
existe uma janela em que outro cliente poderia apagar o documento referenciado;
para este trabalho, de um usuário por vez, a janela é irrelevante e o resultado
observado é o mesmo do banco relacional.

### 3. Evidências dos métodos CRUD

Os trechos abaixo são saídas reais dos programas `python3 -m parte1_relacional`
e `python3 -m parte2_mongodb`, com as entradas digitadas logo acima de cada
bloco. O PostgreSQL é o RDS; o MongoDB é o cluster configurado em `MONGO_URL`
(mesmo programa, mesmas coleções e mesmos validadores usados na instância EC2).

#### 3.1 PostgreSQL — INSERT, SELECT, UPDATE, DELETE

Entradas: `1, 1` + dados; `1, 2` + CPF; `1, 3` + CPF + campos; `1, 4` + CPF.

```text
Escolha: usuário — colunas: cpf, nome, data_nascimento, email, telefone, login, senha
1. Inserir  2. Consultar  3. Atualizar  4. Apagar: Colunas e valores (coluna=valor,...): [
  {
    "cpf": "88888888888",
    "nome": "Ana Relatorio",
    "data_nascimento": "2000-05-10",
    "email": [ "ana@ufs.br" ],
    "telefone": [ "79999990000" ],
    "login": "ana.relatorio",
    "senha": null
  }
]

-- Consultar o mesmo CPF devolve o registro recém-inserido (SELECT)
-- Atualizar nome e login devolve a linha já alterada (UPDATE)
  {
    "cpf": "88888888888",
    "nome": "Ana Relatorio Silva",
    ...
    "login": "ana.silva",
    ...
  }

-- Apagar pelo CPF devolve a linha removida (DELETE)
```

E as restrições do próprio PostgreSQL, nos mesmos programas:

```text
Não foi possível concluir: duplicate key value violates unique constraint "pk_usuario"
Não foi possível concluir: insert or update on table "professor" violates
foreign key constraint "fk_usuario"
```

#### 3.2 MongoDB — INSERT, FIND, UPDATE, DELETE

Entradas: `1, 1` + documento; `1, 2` + filtro; `1, 3` + filtro + campos; `1, 4`
+ filtro.

```text
Escolha: 1. Inserir  2. Consultar  3. Atualizar  4. Apagar: Dados de usuário em JSON: Inserido com _id 6b0da6573a62b6744253a58a.

Escolha: 1. Inserir  2. Consultar  3. Atualizar  4. Apagar: Filtro em JSON (ou {} para listar tudo): [
  {
    "_id": "6b0da6573a62b6744253a58a",
    "cpf": "88888888888",
    "nome": "Ana Relatorio"
  }
]

Escolha: 1. Inserir  2. Consultar  3. Atualizar  4. Apagar: Filtro para localizar o registro em JSON: Campos que serão alterados em JSON: Registro atualizado.

Escolha: 1. Inserir  2. Consultar  3. Atualizar  4. Apagar: Filtro para localizar o registro em JSON: Registro apagado.

-- Consultar de novo depois do DELETE devolve lista vazia
Filtro em JSON (ou {} para listar tudo): []
```

O `_id` devolvido no `INSERT` é o mesmo documento encontrado no `FIND`, alterado
no `UPDATE` (`"nome": "Ana Relatorio Silva"`) e ausente depois do `DELETE`.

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
