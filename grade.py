import argparse
import csv
import os
import xml.etree.ElementTree as ET
from caminhos import get_paths
from validador import validate_mappings


DAYS = ("seg", "ter", "qua", "qui", "sex", "sab")

def fetch_classes(classes_file):
    classes_dictionary = dict()
    with open(classes_file, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for row in reader:
            classes_dictionary[row["codigo"]] = (row["turma"], row["turno"])

    return classes_dictionary

def fetch_teachers(teachers_file):
    teachers_dictionary = dict()
    with open(teachers_file, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for row in reader:
            teachers_dictionary[row["codigo"]] = row["abr"]

    return teachers_dictionary


def fetch_siga_data(siga_file):
    siga_data = dict()
    with open(siga_file, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for row in reader:
            siga_data[(row["turma"], row["codigo"])] = row["abr"]

    return siga_data


def fetch_integration(integration_file):
    integration_dictionary = dict()
    with open(integration_file, "r", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        for row in reader:
            key = (row["turma"], row["disciplina"])
            integration_dictionary[key] = row["siga"]

    return integration_dictionary

# função para mapear período para turno e número do período
def map_term_to_shift(term):
    timetables_term_map = {
        "1":  ("M", "1"),
        "2":  ("M", "2"),
        "3":  ("M", "3"),
        "4":  ("M", "4"),
        "5":  ("T", "1"),
        "6":  ("T", "2"),
        "7":  ("T", "3"),
        "8":  ("T", "4"),
        "9":  ("N", "1"),
        "10": ("N", "2"),
        "11": ("N", "3"),
        "12": ("N", "4"),
    }

    return timetables_term_map.get(term, ("", ""))

def sort_key(item):
    (turma, turno, periodo), _ = item
    numero, curso = turma.split(" ", 1)
    return (turno, curso, int(numero), int(periodo))

# função para processar o XML e gerar o CSV
def xml_to_schedule_csv(exemplo=False):
    paths = get_paths(exemplo)
    if not validate_mappings(paths):
        raise SystemExit(1)

    classes_dictionary = fetch_classes(paths["turmas"])
    teachers_dictionary = fetch_teachers(paths["professores"])
    siga_data = fetch_siga_data(paths["siga"])
    integration_dictionary = fetch_integration(paths["integracao"])

    # parsear o arquivo XML
    tree = ET.parse(paths["xml"])
    root = tree.getroot()

    # dicionários para armazenar informações
    subjects = {subject.get("id"): subject.get("name") for subject in root.findall(".//subjects/subject")}
    classes = {cls.get("id"): cls.get("name") for cls in root.findall(".//classes/class")}
    lessons = {lesson.get("id"): {
        "classids": lesson.get("classids"),
        "subjectid": lesson.get("subjectid"),
        "teacherids": lesson.get("teacherids"),
    } for lesson in root.findall(".//lessons/lesson")}

    schedule = dict() # estrutura para armazenar a grade de disciplinas
    teachers = dict() # estrutura para armazenar os professores das disciplinas
    lessons_for_map = list()

    # processar os cards
    for card in root.findall(".//cards/card"):
        lesson_code = card.get("lessonid")
        term_code = card.get("period")
        days = card.get("days")

        if lesson_code in lessons:
            lesson = lessons[lesson_code]
            class_code = lesson["classids"]
            subject_code = lesson["subjectid"]
            teacher_code = lesson["teacherids"]

            if all([subject_code in subjects, class_code in classes]):
                subject_name = subjects[subject_code]
                turma, turno = classes_dictionary[class_code]
                _, periodo_numero = map_term_to_shift(term_code)

                if not turno or not periodo_numero:
                    continue

                # inicializar a grade para a turma | turno | período
                key = (turma, turno, periodo_numero)
                if key not in schedule:
                    schedule[key] = [""] * 6  # seg, ter, qua, qui, sex, sab
                
                if key not in teachers:
                    teachers[key] = [""] * 6  # seg, ter, qua, qui, sex, sab

                codigo_siga = integration_dictionary.get((class_code, subject_code))

                if not codigo_siga:
                    raise ValueError(f"Sem código SIGA para a turma {class_code} e disciplina {subject_code} em timetables/integracao.csv.")

                if (turma, codigo_siga) not in siga_data:
                    raise ValueError(f"O código SIGA {codigo_siga} da turma {turma} não existe em siga/siga.csv.")

                subject_abr = siga_data[(turma, codigo_siga)]

                # atribuir a disciplina ao dia correto
                for i, day in enumerate(days):
                    if day == "1":
                        schedule[key][i] = subject_abr
                        teachers[key][i] = teachers_dictionary.get(teacher_code, "???")
                        lessons_for_map.append({
                            "turma": turma,
                            "turno": turno,
                            "periodo": periodo_numero,
                            "dia": DAYS[i],
                            "codigo_siga": codigo_siga,
                        })

    # escrever o CSV
    os.makedirs(paths["csv"], exist_ok=True)
    with open(paths["csv"] / "grade.csv", "w", encoding="UTF-8", newline="") as file:
        header_counter = 4;
        writer = csv.writer(file, delimiter=";")
        writer.writerow(["turma", "turno", "periodo", "seg", "ter", "qua", "qui", "sex", "sab"])

        for (turma, turno, periodo), days in sorted(schedule.items(), key=sort_key):
            resultado = [f"{professor_primeiro_periodo} / {professor_segundo_periodo}" for professor_primeiro_periodo, professor_segundo_periodo in zip(teachers[(turma, turno, "1")], teachers[(turma, turno, "3")])]

            if header_counter % 4 == 0:
                writer.writerow([""] * 3 + resultado)

            writer.writerow([turma, turno, periodo] + days)
            header_counter += 1

    with open(paths["csv"] / "aulas.csv", "w", encoding="UTF-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["turma", "turno", "periodo", "dia", "codigo_siga"], delimiter=";")
        writer.writeheader()
        writer.writerows(lessons_for_map)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Gera a grade de aulas.")
    parser.add_argument("--exemplo", "--example", action="store_true", help="Usa os arquivos demonstrativos.")
    args = parser.parse_args()
    xml_to_schedule_csv(args.exemplo)
    print("XML processado! Arquivo grade.csv gerado com sucesso!")
