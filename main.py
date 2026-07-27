import argparse
import csv
import subprocess
import sys
from caminhos import get_paths


SCRIPTS = [
    "validador.py",
    "patch.py",
    "grade.py",
    "laboratorios.py",
    "mapa.py",
]


def count_rows(filename):
    with open(filename, newline="", encoding="UTF-8") as file:
        return sum(1 for _ in csv.DictReader(file, delimiter=";"))


def main():
    parser = argparse.ArgumentParser(description="Executa todo o fluxo de geração.")
    parser.add_argument("--exemplo", "--example", action="store_true", help="Usa os arquivos demonstrativos.")
    args = parser.parse_args()
    paths = get_paths(args.exemplo)

    for script in SCRIPTS:
        print(f"\nExecutando {script}...", flush=True)
        command = [sys.executable, script]
        if args.exemplo:
            command.append("--exemplo")
        result = subprocess.run(command)
        if result.returncode != 0:
            print(f"\nProcesso interrompido em {script}.", flush=True)
            return result.returncode

    reservations = count_rows(paths["csv"] / "laboratorios.csv")
    print(f"\nReservas de laboratório aplicadas: {reservations}", flush=True)
    print("Processo concluído com sucesso.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
