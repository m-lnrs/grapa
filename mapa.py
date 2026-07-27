#!/usr/bin/env python3
"""Gera um mapa de salas com reservas fixas, continuidade e validação.

O script mantém a lógica de negócio de mapa.py (somente noturno, períodos 1 e
3), mas trata todas as salas como recursos ocupáveis, inclusive laboratórios
fixos. Disciplinas com vários encontros são alocadas em bloco sempre que uma
mesma sala puder atendê-las em todos os horários.
"""

import csv
import argparse
from pathlib import Path
from caminhos import get_paths


DAYS = ("seg", "ter", "qua", "qui", "sex", "sab")
TRUE_VALUES = {"1", "s", "sim", "true", "yes"}


class Space:
    def __init__(self, room: str, capacity: int | None, free_allocation: bool) -> None:
        self.room = room
        self.capacity = capacity
        self.free_allocation = free_allocation


class Event:
    def __init__(self, row_index: int, turma: str, subject: str, day: str, periodo: str, codigo_siga: str = "") -> None:
        self.row_index = row_index
        self.turma = turma
        self.subject = subject
        self.day = day
        self.periodo = periodo
        self.codigo_siga = codigo_siga
        self.students: int | None = None
        self.sala_fixa: str | None = None
        self.sala_reservada: str | None = None
        self.room = ""
        self.strategy = ""

    @property
    def key(self) -> tuple[str, str]:
        return (self.turma, self.subject)

    @property
    def slot(self) -> tuple[str, str]:
        return (self.day, self.periodo)


def clean(value: str | None) -> str:
    return (value or "").strip()


def fetch_csv(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="UTF-8") as file:
        return [{key: clean(value) for key, value in row.items()} for row in csv.DictReader(file, delimiter=";")]


def fetch_spaces(path: Path) -> dict[str, Space]:
    spaces: dict[str, Space] = {}
    for row in fetch_csv(path):
        room = row["sala"]
        if not room:
            continue
        capacity_value = row.get("capacidade", "")
        capacity = int(capacity_value) if capacity_value else None
        spaces[room] = Space(room, capacity, row.get("livre", "").lower() in TRUE_VALUES)
    return spaces


def fetch_students(path: Path) -> dict[tuple[str, str], tuple[int, str | None]]:
    students: dict[tuple[str, str], tuple[int, str | None]] = {}
    for row in fetch_csv(path):
        room = row["sala"]
        sala_fixa = None if room in {"", "0"} else room
        students[(row["turma"], row["codigo"])] = (int(row["alunos"]), sala_fixa)
    return students


def fetch_lessons(path: Path) -> dict[tuple[str, str, str, str], str]:
    lessons: dict[tuple[str, str, str, str], str] = {}
    for row in fetch_csv(path):
        key = (row["turma"], row["turno"], row["periodo"], row["dia"])
        # Mantém a mesma regra de grade.py: se o XML tiver mais de um cartão
        # para a mesma célula, o último cartão processado prevalece.
        lessons[key] = row["codigo_siga"]
    return lessons


def fetch_laboratories(path: Path) -> dict[tuple[str, str, str, str], str]:
    reservations: dict[tuple[str, str, str, str], str] = {}
    for row in fetch_csv(path):
        key = (row["turma"], row["codigo"], row["dia"], row["periodo"])
        reservations[key] = row["sala"]
    return reservations


def fetch_schedule(path: Path, lessons: dict[tuple[str, str, str, str], str], students: dict[tuple[str, str], tuple[int, str | None]], laboratories: dict[tuple[str, str, str, str], str], allocation_days: tuple[str, ...]) -> tuple[list[dict[str, str]], list[Event], list[dict[str, str]]]:
    rows = fetch_csv(path)
    events: list[Event] = []
    issues: list[dict[str, str]] = []

    for row_index, row in enumerate(rows):
        if row.get("turno") != "N" or row.get("periodo") not in {"1", "3"}:
            continue
        turma = row["turma"]
        periodo = row["periodo"]
        for day in allocation_days:
            subject = row.get(day, "")
            if not subject:
                continue
            codigo_siga = lessons.get((turma, row["turno"], periodo, day), "")
            event = Event(row_index, turma, subject, day, periodo, codigo_siga)
            if not codigo_siga:
                event.room = "N/A"
                event.strategy = "sem_codigo_siga"
                issues.append(issue("sem_codigo_siga", event, "", "", "", "Aula da grade não encontrada em csv/aulas.csv; gere a grade novamente."))
                events.append(event)
                continue
            details = students.get((turma, codigo_siga))
            if details is None:
                event.room = "N/A"
                event.strategy = "sem_mapeamento"
                issues.append(issue("sem_mapeamento", event, "", "", "", "Código SIGA da aula não encontrado em siga_patch.csv."))
            else:
                event.students, event.sala_fixa = details
                event.sala_reservada = laboratories.get((turma, codigo_siga, day, periodo))
            events.append(event)
    return rows, events, issues


def issue(kind: str, event: Event, room: str, capacity: str | int, students: str | int, message: str) -> dict[str, str]:
    return {
        "tipo": kind,
        "turma": event.turma,
        "disciplina": event.subject,
        "dia": event.day,
        "periodo": event.periodo,
        "sala": room,
        "capacidade": str(capacity),
        "alunos": str(students),
        "mensagem": message,
    }


def is_available(room: str, event: Event, busy: dict[tuple[str, str, str], Event]) -> bool:
    return (room, event.day, event.periodo) not in busy


def reserve(event: Event, room: str, strategy: str, spaces: dict[str, Space], busy: dict[tuple[str, str, str], Event], issues: list[dict[str, str]], allow_conflict: bool = False) -> bool:
    """Registra uma reserva. Salas fixas conflitantes permanecem visíveis no mapa."""
    slot = (room, event.day, event.periodo)
    existing = busy.get(slot)
    if existing is not None and existing.key != event.key:
        issues.append(issue("conflito_sala", event, room, "", event.students or "", f"Conflita com {existing.turma} — {existing.subject}."))
        if not allow_conflict:
            return False
    else:
        busy[slot] = event

    event.room = room
    event.strategy = strategy
    space = spaces.get(room)
    if space is None:
        issues.append(issue("sala_sem_configuracao", event, room, "", event.students or "", "Inclua a sala em salas.csv para validar sua capacidade."))
    elif space.capacity is not None and event.students is not None and space.capacity < event.students:
        issues.append(issue("capacidade_insuficiente", event, room, space.capacity, event.students, "A sala não comporta todos os alunos matriculados."))
    return True


def compatible_free_rooms(events: list[Event], spaces: dict[str, Space], busy: dict[tuple[str, str, str], Event]) -> list[Space]:
    students = events[0].students or 0
    candidates = []
    for space in spaces.values():
        if not space.free_allocation or space.capacity is None or space.capacity < students:
            continue
        if all(is_available(space.room, event, busy) for event in events):
            candidates.append(space)
    return sorted(candidates, key=lambda space: (space.capacity or 0, space.room))


def reserve_immutable(groups: dict[tuple[str, str], list[Event]], spaces: dict[str, Space], busy: dict[tuple[str, str, str], Event], issues: list[dict[str, str]]) -> None:
    for events in groups.values():
        sala_fixa = events[0].sala_fixa
        if not sala_fixa:
            continue
        for event in events:
            if event.sala_reservada and event.sala_reservada != sala_fixa:
                continue
            reserve(event, sala_fixa, "sala_fixa", spaces, busy, issues, allow_conflict=True)


def reserve_laboratories(events: list[Event], spaces: dict[str, Space], busy: dict[tuple[str, str, str], Event], issues: list[dict[str, str]]) -> None:
    for event in events:
        if not event.sala_reservada or event.room:
            continue
        reserve(event, event.sala_reservada, "laboratorio_reservado", spaces, busy, issues, allow_conflict=True)


def reserve_group(events: list[Event], spaces: dict[str, Space], busy: dict[tuple[str, str, str], Event], issues: list[dict[str, str]]) -> None:
    common_rooms = compatible_free_rooms(events, spaces, busy)
    if common_rooms:
        chosen = common_rooms[0]
        for event in events:
            reserve(event, chosen.room, "grupo_mesma_sala", spaces, busy, issues)
        return

    # Não existe uma sala que cubra todos os encontros. Escolhe uma sala que
    # cubra o maior número possível deles, para reduzir trocas de sala.
    students = events[0].students or 0
    partial_options: list[tuple[int, int, str, Space]] = []
    for space in spaces.values():
        if not space.free_allocation or space.capacity is None or space.capacity < students:
            continue
        coverage = sum(is_available(space.room, event, busy) for event in events)
        if coverage:
            partial_options.append((-coverage, space.capacity - students, space.room, space))

    priority_room: str | None = None
    if partial_options:
        priority_room = min(partial_options)[3].room
        for event in events:
            if is_available(priority_room, event, busy):
                reserve(event, priority_room, "grupo_sala_principal", spaces, busy, issues)

    for event in events:
        if event.room:
            continue
        fitting = [space for space in spaces.values() if space.free_allocation and space.capacity is not None and space.capacity >= students and is_available(space.room, event, busy)]
        if fitting:
            chosen = min(fitting, key=lambda space: (space.capacity - students, space.room))
            reserve(event, chosen.room, "troca_necessaria", spaces, busy, issues)
            continue

        available = [space for space in spaces.values() if space.free_allocation and space.capacity is not None and is_available(space.room, event, busy)]
        if available:
            chosen = max(available, key=lambda space: (space.capacity or 0, space.room))
            reserve(event, chosen.room, "maior_sala_disponivel", spaces, busy, issues)
            continue

        event.room = "N/A"
        event.strategy = "sem_sala"
        issues.append(issue("sem_sala", event, "", "", students, "Não há sala de alocação livre disponível neste horário."))


def allocate_free_groups(groups: dict[tuple[str, str], list[Event]], spaces: dict[str, Space], busy: dict[tuple[str, str, str], Event], issues: list[dict[str, str]]) -> None:
    pending = [events for events in groups.values() if not events[0].sala_fixa and not events[0].room]
    while pending:
        # O grupo com menos salas comuns é o mais restrito e deve ser tratado primeiro.
        pending.sort(key=lambda events: (len(compatible_free_rooms(events, spaces, busy)), -len(events), -(events[0].students or 0), events[0].turma, events[0].subject))
        reserve_group(pending.pop(0), spaces, busy, issues)


def write_csv(path: Path, headers: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="UTF-8") as file:
        writer = csv.DictWriter(file, fieldnames=headers, delimiter=";", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_map(rows: list[dict[str, str]], events: list[Event], output: Path, saturday_remote: bool) -> None:
    by_cell = {(event.row_index, event.day): event.room or "N/A" for event in events}
    output_rows: list[dict[str, str]] = []
    for row_index, row in enumerate(rows):
        # Mantém o mesmo recorte de mapa.py: noturno, períodos 1 e 3.
        if row.get("turno") != "N" or row.get("periodo") not in {"1", "3"}:
            continue
        row = row.copy()
        for day in DAYS:
            if row.get(day):
                if day == "sab" and saturday_remote:
                    row[day] = "REMOTO"
                else:
                    row[day] = by_cell.get((row_index, day), "N/A")
        output_rows.append(row)
    write_csv(output, list(rows[0].keys()), output_rows)


def validate(events: list[Event], issues: list[dict[str, str]]) -> None:
    assignment: dict[tuple[str, str, str], list[Event]] = {}
    for event in events:
        if event.room and event.room != "N/A":
            slot = (event.room, event.day, event.periodo)
            if slot not in assignment:
                assignment[slot] = []
            assignment[slot].append(event)
    for (room, _day, _period), same_slot in assignment.items():
        if len({event.key for event in same_slot}) > 1:
            for event in same_slot:
                issues.append(issue("conflito_validacao", event, room, "", event.students or "", "Conflito confirmado na validação final."))


def append_once(values: list[str], value: str) -> None:
    if value not in values:
        values.append(value)


def build_report(events: list[Event], issues: list[dict[str, str]]) -> list[dict[str, str]]:
    groups: dict[tuple[str, str, str], list[Event]] = {}
    for event in events:
        key = (event.turma, event.codigo_siga, event.subject)
        if key not in groups:
            groups[key] = []
        groups[key].append(event)

    report_rows = []
    for events_of_subject in groups.values():
        first_event = events_of_subject[0]
        meetings = []
        rooms = []
        strategies = []
        problems = []
        has_error = False
        has_warning = False

        for event in events_of_subject:
            room = event.room or "N/A"
            meetings.append(f"{event.day}/{event.periodo}={room}")
            append_once(rooms, room)
            append_once(strategies, event.strategy)

            for item in issues:
                same_event = all([
                    item["turma"] == event.turma,
                    item["disciplina"] == event.subject,
                    item["dia"] == event.day,
                    item["periodo"] == event.periodo,
                ])
                if same_event:
                    append_once(problems, f"{item['tipo']}: {item['mensagem']}")
                    if item["tipo"] == "capacidade_insuficiente":
                        has_warning = True
                    else:
                        has_error = True

        multiple_rooms = len(events_of_subject) > 1 and "N/A" not in rooms and len(rooms) > 1
        if has_error:
            status = "ERRO"
        elif has_warning or multiple_rooms:
            status = "ATENÇÃO"
            if multiple_rooms:
                append_once(problems, "Aulas em salas diferentes.")
        else:
            status = "OK"

        same_room = "N/A"
        if len(events_of_subject) > 1:
            same_room = "NÃO" if "N/A" in rooms or multiple_rooms else "SIM"

        report_rows.append({
            "turma": first_event.turma,
            "codigo": first_event.codigo_siga,
            "disciplina": first_event.subject,
            "alunos": str(first_event.students or ""),
            "sala_fixa": first_event.sala_fixa or "",
            "encontros": " | ".join(meetings),
            "salas_usadas": " | ".join(rooms),
            "mesma_sala": same_room,
            "estrategias": " | ".join(strategies),
            "status": status,
            "problemas": " | ".join(problems),
        })

    priority = {"ERRO": 0, "ATENÇÃO": 1, "OK": 2}
    return sorted(report_rows, key=lambda row: (priority[row["status"]], row["turma"], row["disciplina"]))


def main() -> None:
    parser = argparse.ArgumentParser(description="Gera mapa de salas com validação e relatórios.")
    parser.add_argument("--exemplo", "--example", action="store_true", help="Usa os arquivos demonstrativos.")
    parser.add_argument("--grade", type=Path)
    parser.add_argument("--aulas", type=Path)
    parser.add_argument("--siga", type=Path)
    parser.add_argument("--salas", type=Path)
    parser.add_argument("--laboratorios", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--relatorio", type=Path)
    parser.add_argument(
        "--alocar-sabado",
        action="store_true",
        help="Inclui sábado na alocação presencial. Sem esta opção, aulas de sábado aparecem como REMOTO e não ocupam salas.",
    )
    args = parser.parse_args()
    paths = get_paths(args.exemplo)
    grade_file = args.grade or paths["csv"] / "grade.csv"
    lessons_file = args.aulas or paths["csv"] / "aulas.csv"
    siga_file = args.siga or paths["siga_patch"]
    rooms_file = args.salas or paths["salas"]
    laboratories_file = args.laboratorios or paths["csv"] / "laboratorios.csv"
    output_file = args.output or paths["csv"] / "mapa.csv"
    report_file = args.relatorio or paths["csv"] / "relatorio.csv"

    spaces = fetch_spaces(rooms_file)
    students = fetch_students(siga_file)
    lessons = fetch_lessons(lessons_file)
    laboratories = fetch_laboratories(laboratories_file)
    allocation_days = DAYS if args.alocar_sabado else DAYS[:-1]
    rows, events, issues = fetch_schedule(grade_file, lessons, students, laboratories, allocation_days)
    groups: dict[tuple[str, str], list[Event]] = {}
    for event in events:
        if event.room != "N/A":
            if event.key not in groups:
                groups[event.key] = []
            groups[event.key].append(event)

    busy: dict[tuple[str, str, str], Event] = {}
    reserve_immutable(groups, spaces, busy, issues)
    reserve_laboratories(events, spaces, busy, issues)
    allocate_free_groups(groups, spaces, busy, issues)
    validate(events, issues)
    write_map(rows, events, output_file, saturday_remote=not args.alocar_sabado)

    report_headers = ["turma", "codigo", "disciplina", "alunos", "sala_fixa", "encontros", "salas_usadas", "mesma_sala", "estrategias", "status", "problemas"]
    write_csv(report_file, report_headers, build_report(events, issues))

    fail = sum(event.room == "N/A" for event in events)
    conflicts = sum(row["tipo"] == "conflito_validacao" for row in issues)
    print(f"Mapa gerado: {output_file}")
    print(f"Aulas processadas: {len(events)} | Sem sala: {fail} | Conflitos confirmados: {conflicts}")
    print("Sábado: alocação presencial" if args.alocar_sabado else "Sábado: remoto (sem alocação de salas)")
    print(f"Relatório: {report_file}")


if __name__ == "__main__":
    main()
