import argparse
import csv
import sys
from caminhos import get_paths


REQUIRED_COLUMNS = {"turma", "codigo", "alunos"}


def clean(value):
    return (value or "").strip()


def read_patch(filename):
    patch = {}
    errors = []
    rows_read = 0

    with open(filename, newline="", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        headers = set(reader.fieldnames or [])
        missing_columns = REQUIRED_COLUMNS - headers
        if missing_columns:
            errors.append(f"Cabeçalhos ausentes: {', '.join(sorted(missing_columns))}.")
            return patch, rows_read, errors

        for line_number, row in enumerate(reader, start=2):
            turma = clean(row.get("turma"))
            codigo = clean(row.get("codigo"))
            alunos = clean(row.get("alunos"))

            if not any([turma, codigo, alunos]):
                continue

            rows_read += 1
            if not turma or not codigo or not alunos:
                errors.append(f"Linha {line_number}: turma, codigo e alunos são obrigatórios.")
                continue

            if not alunos.isdigit():
                errors.append(f"Linha {line_number}: alunos deve ser um número inteiro não negativo.")
                continue

            key = (turma, codigo)
            if key in patch:
                errors.append(f"Linha {line_number}: turma {turma} e código {codigo} aparecem mais de uma vez.")
                continue

            patch[key] = alunos

    return patch, rows_read, errors


def read_siga(filename):
    rows = []
    keys = set()
    errors = []

    with open(filename, newline="", encoding="UTF-8") as file:
        reader = csv.DictReader(file, delimiter=";")
        headers = list(reader.fieldnames or [])
        missing_columns = REQUIRED_COLUMNS - set(headers)
        if missing_columns:
            errors.append(f"siga.csv não possui os cabeçalhos: {', '.join(sorted(missing_columns))}.")
            return rows, headers, keys, errors

        for line_number, row in enumerate(reader, start=2):
            turma = clean(row.get("turma"))
            codigo = clean(row.get("codigo"))
            alunos = clean(row.get("alunos"))

            if not turma or not codigo or not alunos:
                errors.append(f"siga.csv, linha {line_number}: turma, codigo e alunos são obrigatórios.")
                continue

            key = (turma.split()[-1], codigo)
            if key in keys:
                errors.append(f"siga.csv, linha {line_number}: turma {key[0]} e código {codigo} aparecem mais de uma vez.")
                continue

            keys.add(key)
            rows.append(row)

    return rows, headers, keys, errors


def print_errors(errors):
    print("Patch não aplicado. Corrija os itens abaixo:")
    for error in errors:
        print(f"- {error}")


def print_warnings(warnings):
    if not warnings:
        return

    print("Disciplinas do patch ignoradas por não existirem em siga.csv:")
    for warning in warnings:
        print(f"- {warning}")


def print_warning_summary(warnings):
    if not warnings:
        return

    courses = {}
    for warning in warnings:
        turma = warning.split()[1]
        if turma not in courses:
            courses[turma] = 0
        courses[turma] += 1

    print("Disciplinas ignoradas por curso:")
    for turma in sorted(courses):
        print(f"- {turma}: {courses[turma]}")


def write_csv(filename, rows, headers):
    with open(filename, "w", newline="", encoding="UTF-8") as file:
        writer = csv.DictWriter(file, fieldnames=headers, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def main(exemplo=False):
    paths = get_paths(exemplo)
    patch, patch_rows, errors = read_patch(paths["patch"])
    siga, headers, siga_keys, siga_errors = read_siga(paths["siga"])
    errors.extend(siga_errors)
    warnings = []

    for turma, codigo in sorted(patch):
        if (turma, codigo) not in siga_keys:
            warnings.append(f"turma {turma} e código {codigo}")

    if errors:
        print_errors(errors)
        return 1

    updates = 0
    for row in siga:
        key = (row["turma"].split()[-1], row["codigo"])
        if key in patch:
            row["alunos"] = patch[key]
            updates += 1

    write_csv(paths["siga_patch"], siga, headers)
    print("Patch aplicado com sucesso.")
    print(f"Linhas lidas do SIGA: {patch_rows}")
    print(f"Matrículas atualizadas: {updates}")
    print(f"Linhas sem correspondência em siga.csv: {len(warnings)}")
    print_warning_summary(warnings)
    print_warnings(warnings)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Atualiza as matrículas da base SIGA.")
    parser.add_argument("--exemplo", "--example", action="store_true", help="Usa os arquivos demonstrativos.")
    args = parser.parse_args()
    sys.exit(main(args.exemplo))
