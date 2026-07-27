from pathlib import Path


def get_paths(exemplo=False):
    if exemplo:
        return {
            "xml": Path("timetables/exemplo/horario.xml"),
            "turmas": Path("timetables/exemplo/turmas.csv"),
            "professores": Path("timetables/exemplo/professores.csv"),
            "integracao": Path("timetables/exemplo/integracao.csv"),
            "siga": Path("siga/exemplo/siga.csv"),
            "patch": Path("siga/exemplo/patch.csv"),
            "siga_patch": Path("siga/exemplo/siga_patch.csv"),
            "reservas": Path("timetables/exemplo/reservas.csv"),
            "salas": Path("salas.csv"),
            "csv": Path("csv/exemplo"),
        }

    return {
        "xml": Path("timetables/horario.xml"),
        "turmas": Path("timetables/turmas.csv"),
        "professores": Path("timetables/professores.csv"),
        "integracao": Path("timetables/integracao.csv"),
        "siga": Path("siga/siga.csv"),
        "patch": Path("siga/patch.csv"),
        "siga_patch": Path("siga/siga_patch.csv"),
        "reservas": Path("reservas.csv"),
        "salas": Path("salas.csv"),
        "csv": Path("csv"),
    }
