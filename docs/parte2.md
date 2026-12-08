# Parte 2 — MongoDB

## Pesquisa e modelo

Bancos NoSQL podem guardar dados como pares de chave e valor, documentos, colunas ou grafos. Para esta parte do trabalho, o banco definido é o MongoDB, que armazena documentos BSON em coleções e permite consultá-los com MQL.

Para manter o mapeamento fácil de conferir, cada tabela do script `universidade` corresponde a uma coleção MongoDB, e cada linha corresponde a um documento. As chaves que relacionam tabelas continuam como campos nos documentos.

O método escolhido foi **referenciar**, e não embutir documentos. Usuário, estudante, curso e vínculo são consultados e alterados de forma independente no CRUD e reaproveitados na integração da Parte 3, então guardar cada um em sua própria coleção e ligá-los pelas chaves evita repetir os mesmos dados em vários documentos e as anomalias de atualização que isso traria (mudar o nome de um curso obrigaria a atualizar todos os vínculos que copiaram esse nome).

## Mapeamento e esquema das 16 coleções

O `universidade.sql` define 16 tabelas. Todas estão representadas abaixo e
possuem um validador `$jsonSchema` em [`parte2_mongodb/esquema.json`](../parte2_mongodb/esquema.json).
Os nomes de coleção estão no plural; cada documento corresponde a uma linha da
tabela de origem. Campos de chave estrangeira são guardados como valores de
chave, sem embutir o documento referenciado. As regras exatas de tipo, tamanho,
campos obrigatórios, valores `enum` e nulidade estão declaradas no JSON Schema.

| Tabela relacional | Coleção MongoDB | Campos e finalidade | Chave e referências mapeadas |
| --- | --- | --- | --- |
| `usuario` | `usuarios` | `cpf`, `nome`, `data_nascimento`, `email`, `telefone`, `login`, `senha`. CPF fica como string para preservar zeros; e-mail e telefone são arrays de strings; nascimento é BSON Date. | `cpf` é chave primária; `login` é único quando informado. `cpf` é referenciado por `professores` e `estudantes`. `cpf` e `nome` são obrigatórios. |
| `professor` | `professores` | `mat_professor`, `cpf`, `departamento`, `formacao`, `data_admissao`, `tipo_jornada_trabalho`, `salario`. | `mat_professor` é chave primária; `cpf` tem unicidade parcial quando informado. `cpf` aponta para `usuarios.cpf`; `departamento` aponta para `departamentos.cod_depto`. Matrícula é obrigatória. Formação e jornada mantêm os enums do SQL. |
| `departamento` | `departamentos` | `cod_depto`, `nome`, `chefe`, `orcamento`, `comissal`. | `cod_depto` é chave primária; `chefe` referencia `professores.mat_professor`. Código e nome são obrigatórios; orçamento, quando presente, deve ser maior que zero. |
| `curso` | `cursos` | `idcurso`, `nome`, `grau`, `turno`, `campus`, `nivel`. `idCurso` é normalizado para `idcurso`. | `idcurso` é chave primária. Mantém unicidade composta de `nome`, `turno`, `campus` e `nivel` quando campus e nível estão informados. `idcurso`, `nome` e `turno` são obrigatórios; grau, turno e nível preservam os enums. |
| `estudante` | `estudantes` | `mat_estudante`, `cpf`, `mc`, `ano_ingresso`. `MC` é normalizado para `mc`. | `mat_estudante` é chave primária; `cpf` é único quando informado e referencia `usuarios.cpf`. Matrícula é obrigatória. |
| `vinculo` | `vinculos` | `idvinculo`, `mat_estudante`, `curso`, `data_entrada`, `status`, `data_saida`. Datas são BSON Date. | `idvinculo` é chave primária; matrícula referencia `estudantes.mat_estudante` e curso referencia `cursos.idcurso`. O status preserva o enum do SQL. Somente `idvinculo` é obrigatório e único. |
| `projeto` | `projetos` | `id_projeto`, `descricao`. | `id_projeto` é chave primária e obrigatório. |
| `plano` | `planos` | `id_projeto`, `mat_professor`, `mat_estudante`, `ano`. | Chave primária composta por `mat_estudante` e `ano`. Os demais campos referenciam `projetos.id_projeto`, `professores.mat_professor` e `estudantes.mat_estudante`. Matrícula e ano são obrigatórios. |
| `disciplina` | `disciplinas` | `cod_disc`, `nome`, `pre_req`, `creditos`, `depto_responsavel`. | `cod_disc` é chave primária; `pre_req` referencia outra `disciplinas.cod_disc`, e `depto_responsavel` referencia `departamentos.cod_depto`. Código e nome são obrigatórios; créditos devem ser de 1 a 11. |
| `semestre` | `semestres` | `ano`, `semestre`, `data_inicio`, `data_fom`. Datas são BSON Date; `data_fom` mantém o nome escrito no SQL de origem. | Chave primária composta por `ano` e `semestre`; ambos obrigatórios. É referenciada pelo par de campos homônimo em `turmas`. |
| `sala` | `salas` | `id_sala`, `descricao`. | `id_sala` é chave primária e obrigatório. |
| `horario` | `horarios` | `id_horario`, `dia`, `slot`. | `id_horario` é chave primária; `id_horario`, `dia` e `slot` são obrigatórios. |
| `turma` | `turmas` | `id_turma`, `cod_disc`, `numero`, `ano`, `semestre`. | `id_turma` é chave primária; também mantém a chave natural única `cod_disc` + `numero` + `semestre` + `ano` quando todos os componentes estão presentes. `cod_disc` referencia `disciplinas.cod_disc`; `ano` + `semestre` referencia `semestres`. `id_turma` e `cod_disc` são obrigatórios. |
| `leciona` | `lecionas` | `id_turma`, `mat_professor`; documento de associação entre turma e professor. | Chave primária composta por `id_turma` e `mat_professor`, que referenciam `turmas.id_turma` e `professores.mat_professor`. Ambos obrigatórios. |
| `alocacao` | `alocacoes` | `id_turma`, `id_horario`, `id_sala`; associação de turma a horário e sala. | Chave primária composta por `id_turma` e `id_horario`; unicidade adicional em `id_horario` + `id_sala` quando a sala está informada. O SQL de origem não declara chaves estrangeiras nesta tabela, então o mapeamento não inventa essas restrições. Os campos da chave primária são obrigatórios. |
| `cursa` | `cursas` | `mat_estudante`, `id_turma`, `nota`; matrícula do estudante em uma turma, com nota opcional. | Chave primária composta por `mat_estudante` e `id_turma`, que referenciam `estudantes.mat_estudante` e `turmas.id_turma`. Ambos obrigatórios. |

Os validadores do MongoDB verificam tipos, campos obrigatórios, domínios e
tamanhos; os índices únicos aplicam as chaves primárias e restrições `UNIQUE`.
Os valores das chaves estrangeiras ficam armazenados nos documentos. Como o
MongoDB não oferece `FOREIGN KEY`, a aplicação verifica referências no CRUD de
estudantes e vínculos, e bloqueia exclusões referenciadas nos casos descritos na
seção de integridade referencial. A carga inicial lê as tabelas do PostgreSQL,
que já aplica as restrições relacionais. A tabela abaixo resume os índices
únicos criados por `esquema.py`.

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
