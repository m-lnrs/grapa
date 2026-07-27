import argparse
import csv
import sys
import xml.etree.ElementTree as ET
from caminhos import get_paths


DAYS = ("seg", "ter", "qua", "qui", "sex", "sab")
PERIODS = {"9": "1", "11": "3"}
REQUIRED_COLUMNS = {"dia", "laboratorio", "1", "2", "3", "4"}


def clean(value):
    return (value or "").strip()


def read_csv(filename):
    with open(filename, newline="", encoding="UTF-8") as file:
        return list(csv.DictReader(file, delimiter=";"))


def read_reservations(filename):
    reservations = []
    errors = []
    rooms_and_days = set()

    with open(filename, newline="", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames or [])
        if missing_columns:
            return reservations, [f"Cabeçalhos ausentes em reservas.csv: {', '.join(sorted(missing_columns))}."]

        for line_number, row in enumerate(reader, start=2):
            day = clean(row.get("dia"))
            room = clean(row.get("laboratorio"))
            first = clean(row.get("1"))
            second = clean(row.get("2"))
            third = clean(row.get("3"))
            fourth = clean(row.get("4"))

            if not any([day, room, first, second, third, fourth]):
                continue
            if day not in DAYS:
                errors.append(f"Linha {line_number}: dia inválido: {day}.")
            if not room:
                errors.append(f"Linha {line_number}: laboratorio é obrigatório.")
            if first != second:
                errors.append(f"Linha {line_number}: os períodos 1 e 2 devem ter o mesmo docente.")
            if third != fourth:
                errors.append(f"Linha {line_number}: os períodos 3 e 4 devem ter o mesmo docente.")

            room_and_day = (room, day)
            if room_and_day in rooms_and_days:
                errors.append(f"Linha {line_number}: laboratório {room} aparece mais de uma vez em {day}.")
            rooms_and_days.add(room_and_day)

            if first:
                reservations.append((line_number, day, room, "1", first))
            if third:
                reservations.append((line_number, day, room, "3", third))

    return reservations, errors


def read_teachers(filename):
    by_code = {}
    by_abbreviation = {}
    for row in read_csv(filename):
        code = clean(row.get("codigo"))
        abbreviation = clean(row.get("abr"))
        by_code[code] = abbreviation
        if abbreviation not in by_abbreviation:
            by_abbreviation[abbreviation] = []
        by_abbreviation[abbreviation].append(code)
    return by_code, by_abbreviation


def read_classes(filename):
    return {clean(row.get("codigo")): row for row in read_csv(filename)}


def read_integration(filename):
    return {
        (clean(row.get("turma")), clean(row.get("disciplina"))): clean(row.get("siga"))
        for row in read_csv(filename)
    }


def read_rooms(filename):
    return {clean(row.get("sala")) for row in read_csv(filename) if clean(row.get("sala"))}


def read_schedule(filename, classes, teachers):
    root = ET.parse(filename).getroot()
    lessons = {item.get("id"): item for item in root.findall(".//lessons/lesson")}
    schedule = {}

    for card in root.findall(".//cards/card"):
        period = PERIODS.get(card.get("period"))
        lesson = lessons.get(card.get("lessonid"))
        if not period or lesson is None:
            continue

        class_id = lesson.get("classids")
        class_row = classes.get(class_id)
        if class_row is None or clean(class_row.get("turno")) != "N":
            continue

        teacher = teachers.get(clean(lesson.get("teacherids")), "")
        for index, selected in enumerate(card.get("days", "")):
            if selected != "1":
                continue
            key = (teacher, DAYS[index], period)
            if key not in schedule:
                schedule[key] = []
            schedule[key].append((class_id, clean(lesson.get("subjectid"))))

    return schedule


def write_csv(filename, rows):
    filename.parent.mkdir(parents=True, exist_ok=True)
    with open(filename, "w", newline="", encoding="UTF-8") as file:
        writer = csv.DictWriter(file, fieldnames=["turma", "codigo", "dia", "periodo", "sala"], delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def main(exemplo=False):
    paths = get_paths(exemplo)
    reservations, errors = read_reservations(paths["reservas"])
    teachers, abbreviations = read_teachers(paths["professores"])
    classes = read_classes(paths["turmas"])
    integration = read_integration(paths["integracao"])
    rooms = read_rooms(paths["salas"])
    schedule = read_schedule(paths["xml"], classes, teachers)
    teacher_slots = set()
    rows = []

    for line_number, day, room, period, abbreviation in reservations:
        matches = abbreviations.get(abbreviation, [])
        if len(matches) != 1:
            errors.append(f"Linha {line_number}: abreviação {abbreviation!r} possui {len(matches)} correspondências em professores.csv.")
            continue
        if room not in rooms:
            errors.append(f"Linha {line_number}: laboratório {room} não existe em salas.csv.")
        teacher_slot = (abbreviation, day, period)
        if teacher_slot in teacher_slots:
            errors.append(f"Linha {line_number}: {abbreviation} possui mais de uma reserva em {day}, período {period}.")
        teacher_slots.add(teacher_slot)

        lessons = schedule.get(teacher_slot, [])
        if len(lessons) != 1:
            errors.append(f"Linha {line_number}: {abbreviation} possui {len(lessons)} aulas em {day}, período {period} no horário.")
            continue

        class_id, subject_id = lessons[0]
        class_row = classes[class_id]
        code = integration.get((class_id, subject_id), "")
        if not code:
            errors.append(f"Linha {line_number}: não há código SIGA para a aula de {abbreviation} em {day}, período {period}.")
            continue

        rows.append({
            "turma": clean(class_row.get("turma")),
            "codigo": code,
            "dia": day,
            "periodo": period,
            "sala": room,
        })

    if errors:
        print("Reservas de laboratório não aplicadas. Corrija os itens abaixo:")
        for error in errors:
            print(f"- {error}")
        return 1

    write_csv(paths["csv"] / "laboratorios.csv", rows)
    print("Reservas de laboratório processadas com sucesso.")
    print(f"Reservas aplicadas: {len(rows)}")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Valida e prepara as reservas de laboratório.")
    parser.add_argument("--exemplo", "--example", action="store_true", help="Usa os arquivos demonstrativos.")
    args = parser.parse_args()
    sys.exit(main(args.exemplo))
