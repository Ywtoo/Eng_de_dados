# Parte 2 — MongoDB

## Pesquisa e modelo

Bancos NoSQL podem guardar dados como pares de chave e valor, documentos, colunas ou grafos. Para esta parte do trabalho, o banco definido é o MongoDB, que armazena documentos BSON em coleções e permite consultá-los com MQL.

Para manter o mapeamento fácil de conferir, cada tabela do script `universidade` corresponde a uma coleção MongoDB, e cada linha corresponde a um documento. As chaves que relacionam tabelas continuam como campos nos documentos.

O método escolhido foi **referenciar**, e não embutir documentos. Usuário, estudante, curso e vínculo são consultados e alterados de forma independente no CRUD e reaproveitados na integração da Parte 3, então guardar cada um em sua própria coleção e ligá-los pelas chaves evita repetir os mesmos dados em vários documentos e as anomalias de atualização que isso traria (mudar o nome de um curso obrigaria a atualizar todos os vínculos que copiaram esse nome).

## Restrições

- **Chaves:** índices únicos representam as chaves primárias e restrições `UNIQUE`. Por exemplo, `usuarios.cpf` é único; em `semestres`, a combinação de `ano` e `semestre` é única.
- **`vinculos`:** a única unicidade é `idvinculo`, como no relacional, onde `vinculo` tem só a chave primária — a mesma pessoa pode ter mais de um vínculo, então não existe índice único em `mat_estudante`/`curso`/`data_entrada`.
- **Campos obrigatórios e domínios:** `esquema.json` define tipos, campos obrigatórios e valores permitidos. `esquema.py` aplica essas regras às coleções.
- **Integridade referencial:** os registros copiados vêm do PostgreSQL, que já confere as referências. No CRUD, o Python confere usuário do estudante e estudante/curso do vínculo, e impede apagar esses registros enquanto estiverem em uso.

## Carga e CRUD

`carregar_dados.py` lê as tabelas do PostgreSQL e grava os documentos nas coleções correspondentes. `make mongo-crud` abre o programa de terminal com as operações de inserir, consultar, atualizar e apagar para usuário, estudante, vínculo e curso.

Na apresentação, cada operação será executada pelo menu e seu efeito será mostrado na coleção correspondente no MongoDB Compass.

Digite estes documentos ao escolher **Inserir**:

- Usuário: `{"cpf":"99999999999","nome":"Usuario de teste"}`
- Curso: `{"idcurso":9001,"nome":"Curso de teste","turno":"Noturno"}`
- Estudante: `{"mat_estudante":"T999999","cpf":"99999999999"}`
- Vínculo: `{"idvinculo":9001,"mat_estudante":"T999999","curso":9001,"status":"Ativo"}`

Os campos de data (`data_entrada` e `data_saida`) são gravados como `date` do BSON. No CRUD deles basta digitar no formato `AAAA-MM-DD`, por exemplo `"data_entrada":"2024-03-10"`: como o `json.loads` devolve texto, o programa converte para data antes de gravar e recusa valores em outro formato com uma mensagem. O `carregar_dados.py` faz a mesma conversão ao copiar as datas do PostgreSQL.

Ao escolher **Consultar**, use estes filtros:

- Usuário: `{"cpf":"99999999999"}`
- Curso: `{"idcurso":9001}`
- Estudante: `{"mat_estudante":"T999999"}`
- Vínculo: `{"idvinculo":9001}`

Para **Atualizar**, informe um filtro e depois os campos novos. Exemplo: filtro `{"cpf":"99999999999"}` e campos `{"nome":"Usuario atualizado"}`.

Para **Apagar**, use os mesmos filtros da consulta. Apague nesta ordem para não deixar referências quebradas: vínculo, estudante, usuário e curso. Na demonstração do ETL, porém, mantenho esses registros no banco: é com eles que se mostra, na Parte 3, que a linha criada pelo CRUD chega ao DW (`dim_usuario`, `dim_estudante`, `dim_curso` e `fato_vinculo`). Se já tiver apagado, insira de novo antes de rodar o Hop.

## Ambiente (AWS)

O MongoDB roda em uma instância EC2, sem autenticação, e a conexão fica em `MONGO_URL`:

```bash
MONGO_URL=mongodb://IP-DA-EC2:27017/?authSource=admin
```

Com ela no `.env`:

```bash
make mongo       # aplica o esquema.py e carrega os documentos
make mongo-crud  # abre o CRUD
```

O `carregar_dados.py` copia as tabelas do PostgreSQL configurado em `POSTGRES_URL`, então as duas conexões precisam estar corretas antes da carga. O `docker-compose.yml` (porta 27018) serve apenas para desenvolvimento e teste local.

Nota de operação: em Ubuntu 26.04 (kernel `7.0.0-xx`), o MongoDB 8.0.21–8.0.34 se recusa a iniciar com `MongoDB cannot start: Linux kernel versions 6.19 and newer`. O contorno usado foi adicionar `Environment=GLIBC_TUNABLES=glibc.pthread.rseq=1` no `systemctl edit mongod` e reiniciar o serviço.

## Fontes

- [MongoDB: bancos e coleções](https://www.mongodb.com/docs/manual/core/databases-and-collections/)
- [MongoDB: linguagem MQL](https://www.mongodb.com/docs/manual/reference/mql/)
- [MongoDB: validação com JSON Schema](https://www.mongodb.com/docs/manual/core/schema-validation/specify-json-schema/)
- [MongoDB: índices únicos](https://www.mongodb.com/docs/manual/core/index-unique/)
