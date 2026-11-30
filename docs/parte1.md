# Parte 1 — CRUD relacional (PostgreSQL)

## Tabelas e chaves

O programa mexe nas quatro tabelas do enunciado, no esquema `universidade`:

| Tabela | Chave | Precisa de |
| --- | --- | --- |
| `usuario` | `cpf` | — |
| `professor` | `mat_professor` | um `cpf` que exista em `usuario` |
| `turma` | `id_turma` (vem da sequência `seq_turma`) | `cod_disc`, `ano` e `semestre` existentes |
| `leciona` | `id_turma` + `mat_professor` | turma e professor existentes |

## Como rodar

```bash
make pg-crud
```

O programa lê `POSTGRES_URL` do `.env` (o mesmo endereço usado pelo Hop e pelo
`make check`). O menu pede a tabela, a operação e os dados no formato
`coluna=valor`, separando vários campos por vírgula. Exemplo: `cpf=123,nome=Ana`.

Toda operação usa parâmetros (`%s`) e confere os nomes das colunas antes de
montar o SQL; o resultado da operação é impresso na tela, com a linha
devolvida pelo `RETURNING *`. Erros do banco (chave repetida, referência
inexistente, tipo inválido) aparecem como mensagem, sem derrubar o programa.

## Exemplos de uso

Inserir usuário:

```
cpf=77000000001,nome=Usuario Teste,email={teste@ufs.br}
```

Inserir professor (precisa do usuário acima):

```
mat_professor=T000001,cpf=77000000001,departamento=DCOMP,formacao=Mestrado,data_admissao=2020-02-01,tipo_jornada_trabalho=40h,salario=5000
```

Inserir turma (`id_turma` não é digitado, vem da sequência):

```
cod_disc=COMP0212,numero=90,ano=2019,semestre=1
```

Consultar: filtro `numero=90` na tabela turma, ou `cpf=77000000001` em usuário.

Atualizar: filtro `mat_professor=T000001` e campos `formacao=Doutorado`.

Inserir leciona com o `id_turma` devolvido pela turma (28 no banco atual):

```
id_turma=<id devolvido>,mat_professor=T000001
```

Apagar: na ordem `leciona`, `turma`, `professor` e `usuario`, para não deixar
referências quebradas. Se quiser conferir depois que a linha criada aqui entra
no DW, mantenha o usuário no banco: ele aparece em `dim_usuario` na próxima
execução do ETL (Parte 3).

## Detalhes do esquema

- `turma.id_turma` usa `nextval('universidade.seq_turma')`, mas a carga inicial
  grava ids fixos (1 a 27). Por isso o fim de `sql/universidade.sql` faz
  `setval` com o maior id existente; sem isso o primeiro insert da turma
  tentaria o id 1 e falharia com chave duplicada.
- `usuario.email` e `usuario.telefone` são arrays: digite no formato
  `{a@ufs.br,b@ufs.br}`.
- `professor.formacao` e `professor.tipo_jornada_trabalho` são tipos `ENUM`:
  use `Graduação`, `Especialização`, `Mestrado`, `Doutorado` e `20h`, `40h`, `DE`.
- `leciona` não tem chave própria: para localizar um registro informe as duas
  colunas.

## Ambiente (AWS)

O CRUD roda contra o database `universidade` do RDS; `POSTGRES_URL` no `.env` é
o único ponto de configuração:

```bash
POSTGRES_URL=postgresql://professor:senha@ENDPOINT.rds.amazonaws.com:5432/universidade
```

Com o `.env` preenchido, `make postgres` executa o `sql/universidade.sql` inteiro
no RDS e cria as 16 tabelas do esquema (as 4 do CRUD e as demais) com a carga
inicial usada pelas outras partes. Como o database `universidade` fica no
**mesmo servidor RDS** do `dw` (Parte 3), o mesmo comando aplica o
`sql/estrela.sql` em `DW_POSTGRES_URL`, o outro database do mesmo endpoint.

`make pg-crud` abre o programa; `make check` só confere a conexão.

Os containers do `docker-compose.yml` (portas 5433 e 5434) servem apenas para
desenvolvimento e teste local: na AWS não é preciso subir nada, basta o `.env`
apontar para o RDS.
