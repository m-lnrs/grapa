import argparse
import csv
import sys
import xml.etree.ElementTree as ET
from caminhos import get_paths


def read_mapping(filename, id_column):
    mapping = {}
    duplicates = []

    with open(filename, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for line_number, row in enumerate(reader, start=2):
            item_id = row[id_column].strip()
            if not item_id:
                continue

            if item_id in mapping:
                duplicates.append((line_number, item_id))
            mapping[item_id] = row

    return mapping, duplicates


def read_integration(filename):
    integration = {}
    duplicates = []

    with open(filename, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for line_number, row in enumerate(reader, start=2):
            class_id = row["turma"].strip()
            subject_id = row["disciplina"].strip()
            siga_code = row["siga"].strip()
            key = (class_id, subject_id)

            if key in integration:
                duplicates.append((line_number, key))
            integration[key] = siga_code

    return integration, duplicates


def read_siga(filename):
    siga = set()
    abbreviations = {}

    with open(filename, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for row in reader:
            class_name = row["turma"].strip()
            code = row["codigo"].strip()
            abbreviation = row["abr"].strip()
            siga.add((class_name, code))
            if code not in abbreviations:
                abbreviations[code] = set()
            abbreviations[code].add(abbreviation)

    return siga, abbreviations


def find_duplicate_teacher_abbreviations(teachers):
    abbreviations = {}
    for teacher in teachers.values():
        abbreviation = teacher["abr"].strip()
        if not abbreviation or abbreviation == "???":
            continue
        if abbreviation not in abbreviations:
            abbreviations[abbreviation] = []
        abbreviations[abbreviation].append(teacher)

    return {
        abbreviation: rows
        for abbreviation, rows in abbreviations.items()
        if len(rows) > 1
    }


def print_missing(title, items, filename):
    if not items:
        return

    print(f"\n{title}")
    print(f"Adicionar em: {filename}")
    for item_id, name in items:
        print(f"- {item_id};{name}")


def validate_mappings(paths=None):
    if paths is None:
        paths = get_paths()

    classes, duplicate_classes = read_mapping(paths["turmas"], "codigo")
    teachers, duplicate_teachers = read_mapping(paths["professores"], "codigo")
    integration, duplicate_integration = read_integration(paths["integracao"])
    siga, abbreviations = read_siga(paths["siga"])
    duplicate_teacher_abbreviations = find_duplicate_teacher_abbreviations(teachers)

    root = ET.parse(paths["xml"]).getroot()
    xml_classes = {item.get("id"): item.get("name", "") for item in root.findall(".//classes/class")}
    xml_subjects = {item.get("id"): item.get("name", "") for item in root.findall(".//subjects/subject")}
    xml_teachers = {item.get("id"): item.get("name", "") for item in root.findall(".//teachers/teacher")}
    lessons = {
        item.get("id"): (item.get("classids"), item.get("subjectid"))
        for item in root.findall(".//lessons/lesson")
    }

    missing_classes = sorted((item_id, name) for item_id, name in xml_classes.items() if item_id not in classes)
    missing_teachers = sorted((item_id, name) for item_id, name in xml_teachers.items() if item_id not in teachers)
    invalid_classes = []
    for class_id, row in classes.items():
        if not row["turma"].strip() or row["turno"].strip() not in {"M", "T", "N"}:
            invalid_classes.append((class_id, row["turma"], row["turno"]))

    used_pairs = set()
    invalid_lessons = []
    for card in root.findall(".//cards/card"):
        lesson_id = card.get("lessonid")
        if lesson_id not in lessons:
            invalid_lessons.append(lesson_id)
            continue
        used_pairs.add(lessons[lesson_id])

    missing_integration = []
    invalid_siga_codes = []
    for class_id, subject_id in sorted(used_pairs):
        key = (class_id, subject_id)
        class_name = classes.get(class_id, {}).get("turma", xml_classes.get(class_id, ""))
        subject_name = xml_subjects.get(subject_id, "")
        siga_code = integration.get(key, "")

        if not siga_code:
            missing_integration.append((class_id, subject_id, class_name, subject_name))
        elif (class_name, siga_code) not in siga:
            invalid_siga_codes.append((class_id, subject_id, class_name, siga_code))

    print_missing("TURMAS SEM MAPEAMENTO", missing_classes, paths["turmas"])
    print_missing("PROFESSORES SEM MAPEAMENTO", missing_teachers, paths["professores"])

    if invalid_classes:
        print("\nTURMAS COM DADOS INVÁLIDOS")
        print(f"Corrigir em: {paths['turmas']}")
        for class_id, class_name, shift in invalid_classes:
            print(f"- {class_id};{class_name};{shift}")

    if missing_integration:
        print("\nINTEGRAÇÕES SIGA AUSENTES")
        print(f"Adicionar em: {paths['integracao']}")
        for class_id, subject_id, class_name, subject_name in missing_integration:
            print(f"- turma: {class_name} ({class_id}) | disciplina: {subject_name} ({subject_id})")

    if invalid_siga_codes:
        print("\nCÓDIGOS SIGA INVÁLIDOS")
        print(f"Corrigir em: {paths['integracao']}")
        for class_id, subject_id, class_name, siga_code in invalid_siga_codes:
            print(f"- turma: {class_name} ({class_id}) | disciplina: {subject_id} | código SIGA: {siga_code}")

    inconsistent_abbreviations = sorted((code, values) for code, values in abbreviations.items() if len(values) > 1)
    if inconsistent_abbreviations:
        print("\nABREVIAÇÕES SIGA INCONSISTENTES")
        print("Um mesmo código SIGA deve usar a mesma abreviação em todas as turmas.")
        for code, values in inconsistent_abbreviations:
            print(f"- {code}: {' | '.join(sorted(values))}")

    if duplicate_teacher_abbreviations:
        print("\nABREVIAÇÕES DE DOCENTES DUPLICADAS")
        print("Cada docente deve ter uma abreviação única para integrar reservas de laboratório.")
        for abbreviation, rows in sorted(duplicate_teacher_abbreviations.items()):
            names = " | ".join(row["nome"] for row in rows)
            print(f"- {abbreviation}: {names}")

    if duplicate_classes or duplicate_teachers or duplicate_integration:
        print("\nMAPEAMENTOS DUPLICADOS")
        for line_number, item_id in duplicate_classes:
            print(f"- {paths['turmas']}, linha {line_number}: {item_id}")
        for line_number, item_id in duplicate_teachers:
            print(f"- {paths['professores']}, linha {line_number}: {item_id}")
        for line_number, key in duplicate_integration:
            print(f"- {paths['integracao']}, linha {line_number}: {key[0]};{key[1]}")

    has_error = any([
        missing_classes,
        missing_teachers,
        invalid_classes,
        missing_integration,
        invalid_siga_codes,
        invalid_lessons,
        duplicate_classes,
        duplicate_teachers,
        duplicate_integration,
        inconsistent_abbreviations,
        duplicate_teacher_abbreviations,
    ])

    if invalid_lessons:
        print("\nCARTÕES COM AULAS INVÁLIDAS")
        for lesson_id in sorted(set(invalid_lessons)):
            print(f"- lessonid: {lesson_id}")

    if has_error:
        print("\nValidação interrompida. Corrija os mapeamentos antes de gerar a grade.")
        return False

    print("Mapeamentos validados com sucesso.")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Valida os mapeamentos do Timetables e do SIGA.")
    parser.add_argument("--exemplo", "--example", action="store_true", help="Usa os arquivos demonstrativos.")
    args = parser.parse_args()
    if not validate_mappings(get_paths(args.exemplo)):
        sys.exit(1)
