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

Workflow: `parte3_etl/workflow/etl_estrela.hwf` (configuração `local`).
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
# Limpar Mongo + DW (local ou AWS) e rodar tudo de novo
make reset
make postgres
make mongo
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
       f.qtd_matriculados, f.media_notas, f.qtd_aprovados, f.qtd_reprovados
FROM fato_turma f
JOIN dim_disciplina d ON d.id_disciplina = f.id_disciplina
JOIN dim_semestre s ON s.id_semestre = f.id_semestre
LIMIT 10;

-- Checar CPF duplicado (deve voltar vazio)
SELECT cpf, count(*) FROM dim_usuario GROUP BY cpf HAVING count(*) > 1;
```

## Na AWS

1. Subir o DW no RDS, rodar `sql/estrela.sql` e criar o usuário do ETL (`SELECT, INSERT, UPDATE, DELETE` nas tabelas e `USAGE, SELECT` nas sequences).
2. Trocar `POSTGRES_URL`, `DW_POSTGRES_URL` e `MONGO_URL` no `.env`.
3. Rodar `make etl`.
