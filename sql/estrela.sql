-- Esquema estrela para analisar turmas de graduação.
-- As tabelas dim_* guardam informações descritivas.
-- Cada linha da fato representa uma turma e um professor naquele semestre.

CREATE TABLE IF NOT EXISTS dim_departamento (
    id_departamento INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sigla VARCHAR(50) NOT NULL UNIQUE,
    nome VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_semestre (
    id_semestre INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chave_semestre VARCHAR(10) NOT NULL UNIQUE,
    ano INTEGER NOT NULL,
    periodo INTEGER NOT NULL,
    UNIQUE (ano, periodo)
);

CREATE TABLE IF NOT EXISTS dim_disciplina (
    id_disciplina INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo VARCHAR(20) NOT NULL UNIQUE,
    nome VARCHAR(150) NOT NULL,
    creditos INTEGER,
    sigla_departamento VARCHAR(10)
);

CREATE TABLE IF NOT EXISTS dim_professor (
    id_professor INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    siape VARCHAR(20),
    chave_professor VARCHAR(150) NOT NULL UNIQUE,
    nome VARCHAR(150) NOT NULL,
    jornada VARCHAR(50),
    formacao VARCHAR(100),
    sigla_departamento VARCHAR(10)
);

CREATE TABLE IF NOT EXISTS fato_turma (
    id_fato INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chave_turma TEXT NOT NULL,
    chave_turma_professor TEXT NOT NULL UNIQUE,
    codigo_turma VARCHAR(30),
    id_professor INTEGER REFERENCES dim_professor (id_professor),
    id_disciplina INTEGER NOT NULL REFERENCES dim_disciplina (id_disciplina),
    id_departamento INTEGER REFERENCES dim_departamento (id_departamento),
    id_semestre INTEGER NOT NULL REFERENCES dim_semestre (id_semestre),
    matriculados INTEGER NOT NULL DEFAULT 0,
    media_notas NUMERIC(5, 2),
    aprovados INTEGER,
    reprovados INTEGER
);

-- Dimensões e fatos adicionais para os dados do CRUD (usuário, estudante,
-- curso e vínculo) e para as matrículas em turmas (cursa).

-- Usuário: grão = uma pessoa, chave natural = CPF.
CREATE TABLE IF NOT EXISTS dim_usuario (
    id_usuario INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    cpf VARCHAR(14) NOT NULL UNIQUE,
    nome VARCHAR(100) NOT NULL,
    data_nascimento VARCHAR(10),
    login VARCHAR(45),
    email TEXT,
    telefone TEXT
);

-- Estudante: grão = uma matrícula de estudante.
CREATE TABLE IF NOT EXISTS dim_estudante (
    id_estudante INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    mat_estudante VARCHAR(7) NOT NULL UNIQUE,
    cpf VARCHAR(14),
    nome VARCHAR(100),
    mc NUMERIC(4, 2),
    ano_ingresso INTEGER,
    id_usuario INTEGER REFERENCES dim_usuario (id_usuario)
);

-- Curso: grão = um curso; chave natural = idCurso das fontes.
CREATE TABLE IF NOT EXISTS dim_curso (
    id_curso INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    codigo_curso INTEGER NOT NULL UNIQUE,
    nome VARCHAR(100) NOT NULL,
    grau VARCHAR(30),
    turno VARCHAR(30),
    campus VARCHAR(100),
    nivel VARCHAR(30)
);

-- Vínculo: grão = um vínculo de um estudante com um curso.
CREATE TABLE IF NOT EXISTS fato_vinculo (
    id_fato_vinculo INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chave_vinculo VARCHAR(40) NOT NULL UNIQUE,
    id_vinculo_fonte INTEGER,
    mat_estudante VARCHAR(7) NOT NULL,
    id_estudante INTEGER NOT NULL REFERENCES dim_estudante (id_estudante),
    id_curso INTEGER NOT NULL REFERENCES dim_curso (id_curso),
    status VARCHAR(20),
    data_entrada VARCHAR(10),
    data_saida VARCHAR(10)
);

-- Matrícula: grão = um estudante matriculado em uma turma (cursa).
CREATE TABLE IF NOT EXISTS fato_matricula (
    id_fato_matricula INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chave_matricula VARCHAR(60) NOT NULL UNIQUE,
    mat_estudante VARCHAR(7) NOT NULL,
    chave_turma VARCHAR(60) NOT NULL,
    id_estudante INTEGER NOT NULL REFERENCES dim_estudante (id_estudante),
    nota NUMERIC(4, 2),
    aprovado BOOLEAN GENERATED ALWAYS AS
        (CASE WHEN nota IS NULL THEN NULL ELSE nota >= 5 END) STORED
);
