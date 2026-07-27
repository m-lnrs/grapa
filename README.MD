# GRAPA: Grade de Aulas e Mapa de Salas

Scripts em Python responsáveis por gerar a **Grade de Aulas** e o **Mapa de Salas** da Fatec Ourinhos a partir do horário exportado pelo Timetables e da quantidade de matrículas por disciplina do SIGA.

## Resultado

Após o fluxo completo, os arquivos gerados são:

- `csv/grade.csv`: grade visual por turma, turno, período, dia, disciplina e docente;
- `csv/aulas.csv`: informações técnicas das aulas usados pelo alocador;
- `siga/siga_patch.csv`: base SIGA com o número de alunos atualizado;
- `csv/mapa.csv`: mapa final de salas;
- `csv/relatorio.csv`: relatório de conferência por turma e disciplina.

## Fluxo

```mermaid
flowchart TD
    A[Timetables: horario.xml] --> V[validador.py]
    B[turmas.csv, professores.csv e integracao.csv] --> V
    C[siga/siga.csv] --> V

    V --> D[grade.py]
    A --> D
    B --> D
    C --> D
    D --> E[csv/grade.csv]
    D --> F[csv/aulas.csv]

    G[SIGA: matrículas] --> H[siga/patch.csv]
    H --> I[patch.py]
    C --> I
    I --> J[siga/siga_patch.csv]

    O[Reservas de laboratórios] --> P[laboratorios.py]
    A --> P
    B --> P
    L[salas.csv] --> P
    P --> Q[csv/laboratorios.csv]

    E --> K[mapa.py]
    F --> K
    J --> K
    Q --> K
    L[salas.csv] --> K
    K --> M[csv/mapa.csv]
    K --> N[csv/relatorio.csv]
```

## Requisitos

- Python 3.10 ou superior;
- exportação XML do Timetables;
- acesso ao SIGA para consultar matrículas por disciplina.

Não há dependências externas.

## Arquivos mantidos manualmente

| Caminho | Função | Formato |
| --- | --- | --- |
| `timetables/horario.xml` | Horário exportado pelos coordenadores. | XML exportado pelo Timetables. |
| `timetables/turmas.csv` | Nome e turno de cada turma do XML. | `codigo;turma;turno` |
| `timetables/professores.csv` | Nome e abreviação dos docentes para a grade. | `codigo;nome;abr` |
| `timetables/integracao.csv` | Relação entre os IDs de turma e disciplina do Timetables e o código da disciplina no SIGA. | `turma;disciplina;siga` |
| `siga/siga.csv` | Base oficial de disciplinas, matrículas e salas fixas permanentes. | `turma;codigo;nome;abr;alunos;sala` |
| `siga/patch.csv` | Matrículas copiadas do SIGA. | Deve conter `turma`, `codigo` e `alunos`. |
| `reservas.csv` | Reservas de laboratórios exportadas pelo sistema de reservas. | `dia;laboratorio;1;2;3;4` |
| `salas.csv` | Salas, capacidades e permissão de alocação livre. | `sala;capacidade;livre` |

Não altere os cabeçalhos desses CSVs.

## Arquivos gerados automaticamente

| Caminho | Gerado por | Uso |
| --- | --- | --- |
| `csv/grade.csv` | `grade.py` | Grade visual. |
| `csv/aulas.csv` | `grade.py` | Chave técnica de cada célula da grade; pode ser apagado e será recriado. |
| `siga/siga_patch.csv` | `patch.py` | Entrada atualizada do alocador. |
| `csv/laboratorios.csv` | `laboratorios.py` | Reservas técnicas por turma, disciplina, dia e período. |
| `csv/mapa.csv` | `mapa.py` | Mapa final. |
| `csv/relatorio.csv` | `mapa.py` | Conferência das alocações e problemas. |

## Modo exemplo

Os scripts aceitam `--exemplo` (ou `--example`). Nesse modo, usam os arquivos demonstrativos versionados e gravam saídas separadas. A configuração de salas é compartilhada, pois `salas.csv` não contém informações pessoais:

```bash
python main.py --exemplo
```

| Tipo | Caminhos no modo exemplo |
| --- | --- |
| Entradas do Timetables | `timetables/exemplo/` |
| Entradas do SIGA | `siga/exemplo/` |
| Salas | `salas.csv` |
| Patch gerado | `siga/exemplo/siga_patch.csv` |
| Grade, aulas, laboratórios, mapa e relatório | `csv/exemplo/` |

Também é possível executar cada etapa individualmente com a mesma flag:

```bash
python validador.py --exemplo
python patch.py --exemplo
python grade.py --exemplo
python laboratorios.py --exemplo
python mapa.py --exemplo
```

Sem a flag, os scripts continuam usando os arquivos reais nos caminhos padrão.

## Integração entre Timetables e SIGA

O nome da disciplina informado no Timetables não é usado para localizar as informações no SIGA. A ligação é feita pelo código SIGA:

```mermaid
flowchart LR
    A[horario.xml] -->|ID da turma e da disciplina| B[integracao.csv]
    B -->|codigo SIGA| C[aulas.csv]
    A -->|turma, turno, período e dia| C
    C -->|turma e codigo SIGA| D[mapa.py]
    E[siga_patch.csv] -->|turma e codigo| D
```

A coluna `abr` de `siga/siga.csv` é usada apenas para mostrar nomes compactos em `csv/grade.csv`.

Quando uma turma ou disciplina nova for usada no XML, inclua a relação correspondente em `timetables/integracao.csv`. O código deve existir para aquela turma em `siga/siga.csv`.

## Procedimento por semestre

Execute os comandos na raiz do projeto.

### 1. Atualizar horário e mapeamentos

Substitua `timetables/horario.xml` pela exportação atual do Timetables e execute:

```bash
python validador.py
```

O validador identifica:

- turmas ou professores do XML sem mapeamento;
- turmas com turno inválido;
- pares de turma/disciplina sem código SIGA;
- códigos SIGA inexistentes para a turma;
- códigos duplicados nos CSVs de mapeamento;
- abreviações diferentes para o mesmo código SIGA.

Realize a correção dos arquivos indicados antes de continuar. `grade.py` executa a mesma validação automaticamente e não gera arquivos parciais quando houver erro.

### 2. Atualizar matrículas pelo SIGA

No SIGA, acesse **Matrícula > Consultas > Matrículas por Disciplina**, escolha curso, período e semestre e copie a tabela para `siga/patch.csv`, incluindo o cabeçalho.

Prepare o arquivo:

1. Troque tabulações por `;`.
2. Na coluna `turma`, use as siglas esperadas, como `AGR`, `JGS`, `ADS`, `SEG`, `TCD` ou `AMS`.
3. Preserve ao menos as colunas `turma`, `codigo` e `alunos`.

Em seguida, execute:

```bash
python patch.py
```

O script atualiza apenas `alunos` em `siga/siga_patch.csv`; a sala fixa definida em `siga/siga.csv` é preservada.

Antes de gravar, `patch.py` valida cabeçalhos, valores numéricos em `alunos` e duplicidades de `turma + codigo`. Se houver erro, `siga_patch.csv` não é substituído. Disciplinas presentes no patch, mas ausentes em `siga/siga.csv`, são ignoradas e listadas como aviso; isso permite copiar a consulta completa do SIGA, inclusive disciplinas fora do escopo do mapa.

### 3. Gerar a grade

```bash
python grade.py
```

São gerados `csv/grade.csv` e `csv/aulas.csv`. A grade usa `abr` de `siga/siga.csv` para manter as células compactas; `csv/aulas.csv` preserva o código SIGA usado pelo mapa.

### 4. Processar reservas de laboratórios

Copie a exportação do sistema de reservas para `reservas.csv`, sem alterar a estrutura:

```csv
dia;laboratorio;1;2;3;4
seg;101;Docente A;Docente A;Docente B;Docente B
```

As abreviações exibidas pelo sistema de reservas devem ser idênticas à coluna `abr` de `timetables/professores.csv`. Execute:

```bash
python laboratorios.py
```

O script gera `csv/laboratorios.csv` e interrompe se encontrar laboratório inexistente, abreviação sem correspondência exata ou repetida em `professores.csv`, docente reservado em dois laboratórios no mesmo dia e período, ou aula não localizada no horário. Os períodos `1` e `2`, assim como `3` e `4`, devem conter o mesmo docente.

As reservas são aplicadas por encontro. Portanto, uma disciplina pode usar um laboratório na segunda-feira e outro na quarta-feira. Mantenha em `siga/siga.csv` apenas as salas fixas permanentes; laboratórios reservados devem ser informados em `reservas.csv`.

### 5. Conferir salas e capacidades

Antes de gerar o mapa, revise:

- `siga/siga.csv`, coluna `sala`: informe uma sala fixa quando necessária; use `0` ou deixe vazio para alocação livre;
- `salas.csv`, coluna `capacidade`: lotação do local;
- `salas.csv`, coluna `livre`: use `sim` apenas em locais disponíveis para alocação geral.

Laboratórios com `livre=nao` não são escolhidos livremente, mas podem ser usados por disciplinas que os tenham como sala fixa. Todos os locais, inclusive laboratórios, são verificados contra conflitos.

### 6. Gerar mapa e relatório

```bash
python mapa.py
```

Por padrão, as aulas de sábado aparecem como `REMOTO`, não ocupam salas e não entram nas validações. Para alocação presencial aos sábados:

```bash
python mapa.py --alocar-sabado
```

## Relatório de conferência

`csv/relatorio.csv` possui uma linha por turma e disciplina.

| Coluna | Uso |
| --- | --- |
| `status` | `ERRO` para conflito, falta de sala, sala não configurada ou código SIGA ausente na aula; `ATENÇÃO` para capacidade insuficiente ou encontros em salas diferentes; `OK` quando não há pendência. |
| `encontros` | Dia, período e sala de cada encontro. |
| `salas_usadas` | Salas atribuídas à disciplina. |
| `mesma_sala` | `SIM` se todos os encontros ficaram na mesma sala; `NÃO` se houve troca; `N/A` para disciplina com um único encontro. |
| `estrategias` | Estratégias usadas pelo alocador. |
| `problemas` | Explicação dos erros ou alertas. |

Para localizar disciplinas de 4h que trocaram de sala, filtre `mesma_sala=NÃO` ou `status=ATENÇÃO`.

As estratégias possíveis são:

| Estratégia | Significado |
| --- | --- |
| `sala_fixa` | Sala definida em `siga/siga.csv`. |
| `grupo_mesma_sala` | Todos os encontros receberam a mesma sala. |
| `grupo_sala_principal` | Uma sala atende a maior parte dos encontros. |
| `troca_necessaria` | Um encontro precisou usar sala diferente. |
| `maior_sala_disponivel` | Não havia sala livre com capacidade suficiente. |
| `laboratorio_reservado` | Laboratório reservado para aquele encontro. |
| `sem_codigo_siga` | A aula da grade não foi localizada em `csv/aulas.csv`. Gere a grade novamente. |
| `sem_mapeamento` | O código SIGA não foi encontrado em `siga/siga_patch.csv`. |
| `sem_sala` | Não havia sala de alocação livre disponível. |

## Regras do alocador

O mapa considera apenas turmas noturnas (`turno=N`) e os períodos 1 e 3. As prioridades são:

1. Não permitir duas disciplinas na mesma sala, dia e período.
2. Respeitar salas fixas.
3. Respeitar a capacidade quando possível.
4. Alocar a maior sala disponível quando não houver capacidade suficiente, em vez de deixar a aula sem sala.
5. Manter todos os encontros da disciplina na mesma sala quando possível.

Antes de publicar, corrija todas as linhas com `status=ERRO` e revise as linhas `status=ATENÇÃO`.

## Execução completa

Depois de atualizar `horario.xml` e `siga/patch.csv`, o fluxo completo pode ser executado com:

```bash
python main.py
```

O script executa validação, atualização de matrículas, geração da grade e geração do mapa. Se qualquer etapa falhar, as etapas seguintes não são executadas.

Essa é a mesma ordem do procedimento manual: `validador.py`, `patch.py`, `grade.py`, `laboratorios.py` e `mapa.py`.
