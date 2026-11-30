# Parte 3 — Integração de dados (Apache Hop + PostgreSQL)

## Esquema estrela (`sql/estrela.sql`)

| Tabela | Grão (o que é uma linha) | Chave natural | Fontes |
| --- | --- | --- | --- |
| `dim_departamento` | um departamento/unidade acadêmica | `sigla` | CSV Unidades Acadêmicas, PostgreSQL, MongoDB |
| `dim_disciplina` | um componente curricular | `codigo` | CSV Componentes Curriculares, PostgreSQL, MongoDB |
| `dim_professor` | um professor (cadastrado ou apenas citado na turma) | `chave_professor` (matrícula ou nome) | CSV Docentes, CSV Turmas, PostgreSQL, MongoDB |
| `dim_semestre` | um semestre letivo | `chave_semestre` = `ano\|período` | CSV Turmas 2020–2026, PostgreSQL, MongoDB |
| `dim_usuario` | uma pessoa (base do CRUD relacional e NoSQL) | `cpf` | PostgreSQL `usuario`, MongoDB `usuarios` |
| `dim_estudante` | uma matrícula de estudante | `mat_estudante` | PostgreSQL `estudante`, MongoDB `estudantes` |
| `dim_curso` | um curso | `codigo_curso` (idCurso das fontes) | PostgreSQL `curso`, MongoDB `cursos` |
| `fato_turma` | uma turma **por professor** (turma sem docente entra com `SEM_PROFESSOR`) | `chave_turma_professor` | CSV Turmas 2020–2026, PostgreSQL, MongoDB |
| `fato_vinculo` | um vínculo de um estudante com um curso | `chave_vinculo` = `matrícula\|curso\|data_entrada` | PostgreSQL `vinculo`, MongoDB `vinculos` |
| `fato_matricula` | um estudante matriculado em uma turma (`cursa`) | `chave_matricula` = `matrícula\|turma` | PostgreSQL `cursa`, MongoDB `cursas` |

Observações de modelagem:

- As quatro dimensões principais têm os atributos que o enunciado pede:
  `dim_professor` guarda nome, jornada (`jornada`), formação (`formacao`) e
  departamento de lotação (`sigla_departamento`); `dim_disciplina` guarda
  código, nome, departamento responsável (`sigla_departamento`) e total de
  créditos (`creditos`); `dim_departamento` guarda código/sigla e nome; e
  `dim_semestre` guarda ano e período. A chave substituta de cada dimensão
  (`id_*`) é gerada pelo banco e usada pelos fatos, enquanto as chaves naturais
  continuam com restrição `UNIQUE` para o `InsertUpdate`.
- Os CSVs de turmas são lidos exatamente no recorte pedido (2020 a 2026): o
  pipeline `fato_turma_csv.hpl` e o `dim_semestre.hpl` têm uma entrada para cada
  arquivo anual, de `tur-csv-turmas-de-2020.csv` a `tur-csv-turmas-de-2026.csv`,
  então nenhuma turma de outro ano entra no DW.
- `fato_turma` guarda as métricas do PDF: `matriculados`, `media_notas`, `aprovados`
  (nota ≥ 5) e `reprovados` (nota < 5). Quando a turma tem mais de um professor a
  linha é repetida por professor, então as métricas também se repetem nesse grão.
  As métricas só existem para turmas com notas (PostgreSQL/MongoDB).
- `fato_matricula` é a versão detalhada de `cursa`; `aprovado` é coluna gerada
  (`nota >= 5`) e `chave_turma` aponta para `fato_turma.chave_turma`.
- Colunas de data (`data_nascimento`, `data_entrada`, `data_saida`) ficam em texto
  ISO `AAAA-MM-DD` porque o Hop envia o valor como texto; não são usadas nas
  métricas.
- `projeto`, `plano`, `sala`, `horario` e `alocacao` não têm destino: não fazem
  parte do esquema estrela de turmas do PDF (`alocacao`, `sala` e `horario` estão
  vazios nas duas fontes).

## Execução

Workflow: `parte3_etl/workflow/etl_estrela.hwf`, executado pela configuração
`local` do Hop (é o nome da configuração de execução na máquina, não do banco).
Ordem: departamento → disciplina → professor → usuário → estudante → curso →
semestre → vínculo → fato_turma (CSV, PostgreSQL, MongoDB) → matrícula.

```bash
make etl    # executa o workflow completo
make hop    # abre o projeto no Hop Gui
```

`parte3_etl/abrir_hop.py` lê as URLs do `.env`, transforma em variáveis `HOP_*`
e grava um arquivo de *environment* do Hop antes de chamar `hop-run`/`hop gui`,
porque os metadados usam `${HOP_DW_HOST}` e o Hop não resolve variáveis do
sistema operacional (só as de um environment ou de `hop.properties`).
Sem esse arquivo os pipelines param com `Unable to parse URL jdbc:postgresql://${HOP_DW_HOST}...`.

Cada pipeline grava com `InsertUpdate` na chave natural, então:

- registros iguais no PostgreSQL e no MongoDB viram **uma** linha;
- linhas criadas pelo CRUD (por qualquer um dos CRUDs) entram na próxima execução;
- executar de novo atualiza as linhas existentes, sem duplicar.

## Execução rápida

```bash
# Reinicia tudo no estado da apresentação:
# recria universidade (some o que o CRUD inseriu), recarrega o MongoDB
# e deixa o DW vazio. Usa RESET_POSTGRES_URL para o TRUNCATE.
make reset
make etl
```

Teste rápido no `make mongo-crud`:
- Criar usuário: CPF `99999999999`, nome `Teste Apresentacao`, login `teste.apresentacao`
- Rodar `make etl` e conferir no `dw`:

```sql
SELECT cpf, nome, login FROM dim_usuario WHERE cpf = '99999999999';
```

## Conferência no `dw`

```sql
-- Totais
SELECT 'dim_departamento' AS tabela, count(*) FROM dim_departamento
UNION ALL SELECT 'dim_disciplina', count(*) FROM dim_disciplina
UNION ALL SELECT 'dim_professor', count(*) FROM dim_professor
UNION ALL SELECT 'dim_semestre', count(*) FROM dim_semestre
UNION ALL SELECT 'dim_usuario', count(*) FROM dim_usuario
UNION ALL SELECT 'dim_estudante', count(*) FROM dim_estudante
UNION ALL SELECT 'dim_curso', count(*) FROM dim_curso
UNION ALL SELECT 'fato_turma', count(*) FROM fato_turma
UNION ALL SELECT 'fato_vinculo', count(*) FROM fato_vinculo
UNION ALL SELECT 'fato_matricula', count(*) FROM fato_matricula;

-- Métricas das turmas (disciplina, semestre, matriculados, média, aprovados, reprovados)
SELECT d.codigo, d.nome, s.ano, s.periodo,
       f.matriculados, f.media_notas, f.aprovados, f.reprovados
FROM fato_turma f
JOIN dim_disciplina d ON d.id_disciplina = f.id_disciplina
JOIN dim_semestre s ON s.id_semestre = f.id_semestre
WHERE f.media_notas IS NOT NULL
LIMIT 10;

-- Checar CPF duplicado (deve voltar vazio)
SELECT cpf, count(*) FROM dim_usuario GROUP BY cpf HAVING count(*) > 1;
```

## Na AWS

Este é o ambiente de execução do trabalho. O esquema estrela fica em um database
próprio (`dw`) **no mesmo servidor RDS** onde está a base `universidade`: são
dois databases no mesmo endpoint, cada um com o seu usuário. O `.env` reflete
isso, mudando só o banco e o usuário:

```bash
POSTGRES_URL=postgresql://professor:senha@ENDPOINT.rds.amazonaws.com:5432/universidade
DW_POSTGRES_URL=postgresql://etl_user:senha@ENDPOINT.rds.amazonaws.com:5432/dw
RESET_POSTGRES_URL=postgresql://professor:senha@ENDPOINT.rds.amazonaws.com:5432/dw
```

A `RESET_POSTGRES_URL` existe só por causa do `make reset`: o `etl_user` não tem
`TRUNCATE`, então a limpeza do `dw` é feita com o usuário administrador.

O `abrir_hop.py` monta as variáveis de cada conexão a partir da URL
correspondente, então o Hop passa a ler a `universidade` e a gravar no `dw`
apontando para o mesmo host, cada um com seu login.

Se o `dw` ainda não existir e o usuário da `DW_POSTGRES_URL` for o administrador
do servidor, não é preciso criá-lo à mão: `make postgres` chama o alvo `dw-db`,
que conecta no banco `postgres` do mesmo servidor e cria o `dw` quando falta.
Para o usuário dedicado do ETL, rode uma vez com o administrador:

```sql
CREATE DATABASE dw;                       -- se preferir criar à mão
CREATE USER etl_user WITH PASSWORD 'senha-forte';
GRANT CONNECT ON DATABASE dw TO etl_user;
```

Depois, já conectado ao `dw`, crie as tabelas e libere as permissões do ETL
(`make esquema-postgres`, apontando as duas URLs para o RDS, aplica
`universidade.sql` na base de origem e `estrela.sql` no `dw`):

```sql
GRANT USAGE ON SCHEMA public TO etl_user;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO etl_user;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO etl_user;

-- Vale para tabelas e sequences criadas depois destes grants.
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO etl_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO etl_user;
```

O `USAGE, SELECT` nas sequences é o que permite o `InsertUpdate` gravar quando
quem gera o `id_*` é o `GENERATED ALWAYS AS IDENTITY`, e `USAGE ON SCHEMA` é
necessário para o usuário enxergar as tabelas do schema `public`.

Por fim:

1. Rodar `make etl` com as tabelas do estrela **vazias** — é assim que a
   avaliação acontece. Para zerar antes, `make reset` usa a `RESET_POSTGRES_URL`
   do `.env` (o usuário administrador): o `etl_user` tem só
   `SELECT/INSERT/UPDATE/DELETE` e o PostgreSQL recusa `TRUNCATE` para ele
   (`permission denied for table ...`).
2. As execuções seguintes podem ser feitas com o próprio `etl_user`: por usar
   `InsertUpdate` na chave natural, o ETL atualiza em vez de duplicar.
