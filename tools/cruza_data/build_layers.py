import argparse
import csv
import hashlib
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

TARGET = {"050101", "050110", "050116"}
TOLERANCE = Decimal("0.06")

SOURCES = [
    {
        "id": "SRC-01",
        "file": "1. Generación Anual de residuos municipal_Distrital_2014_2024.csv",
        "hash": "7dc01e5a2f6dc13d390298b08e0da434438d8b3545b8b5fa87882cb09e6f6a58",
        "national": 20650,
        "local": 33,
        "year": "PERIODO",
        "value": "QRESIDUOS_MUN",
        "unit": "t/año",
        "output": "src01_municipal_generation.csv"
    },
    {
        "id": "SRC-02",
        "file": "1. Dataset Generación anual de residuos sólidos domiciliarios y municipales.csv",
        "hash": "ebefab06dccc5c01b9dd1ae7c9c76997b1584f4ebaa1e3d3d250adca7c7b091e",
        "national": 11310,
        "local": 18,
        "year": "ANIO",
        "value": "GENERACION_MUN_TANIO",
        "unit": "Indicadores de población, GPC y generación municipal/domiciliaria",
        "output": "src02_generation_indicators.csv"
    },
    {
        "id": "SRC-03",
        "file": "1. DataSet Composición Anual de residuos domiciliarios_Distrital_2019_2024.csv",
        "hash": "ef969bf07e27275856d2e77396b8bc327bf2fe25229c8f580ea3e953d5df90df",
        "national": 11310,
        "local": 18,
        "year": "PERIODO",
        "value": "QRESIDUOS_DOM",
        "unit": "t/año; 2024 en cuarentena",
        "output": "src03_waste_composition.csv"
    }
]


def normalize_name(value):
    return "".join(c.lower() for c in str(value) if c.isalnum())


def get_field(headers, wanted):
    key = normalize_name(wanted)
    for header in headers:
        if normalize_name(header) == key:
            return header
    return None


def normalize_ubigeo(value):
    if value is None:
        return None
    value = str(value).strip()
    if value.endswith(".0"):
        value = value[:-2]
    digits = "".join(c for c in value if c.isdigit())
    if not digits or len(digits) > 6:
        return None
    return digits.zfill(6)


def parse_number(value):
    if value is None:
        return None
    value = str(value).strip().replace(" ", "")
    if not value:
        return None

    if "," in value and "." in value:
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif "," in value:
        value = value.replace(",", ".")

    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def parse_year(value):
    number = parse_number(value)
    if number is None or number != number.to_integral_value():
        return None
    year = int(number)
    return year if 1900 <= year <= 2100 else None


def classify_src01(ubigeo, year, value):
    value = parse_number(value)

    if value is None or value < 0:
        return "QUARANTINE", "INVALID_PRIMARY_VALUE"

    if year == 2017 and ubigeo in {"050101", "050110"} and value < 100:
        return "QUARANTINE", "ANOMALOUS_LOW_VALUE_2017"

    if year == 2014 and ubigeo == "050116" and value == 0:
        return "QUARANTINE", "AMBIGUOUS_ZERO_2014"

    return "CURATED", ""


def classify_src02(value):
    number = parse_number(value)
    if number is None or number < 0:
        return "QUARANTINE", "INVALID_MUNICIPAL_GENERATION"
    return "CURATED", ""


def classify_src03(year, total, components):
    if year == 2024:
        return "QUARANTINE", "UNIT_INCONSISTENCY_2024"

    if year is None or year < 2019 or year > 2023:
        return "QUARANTINE", "UNEXPECTED_PERIOD"

    total = parse_number(total)
    values = [parse_number(v) for v in components]

    if total is None or not values or any(v is None for v in values):
        return "QUARANTINE", "MISSING_COMPOSITION_VALUES"

    difference = abs(sum(values, Decimal("0")) - total)

    if difference > TOLERANCE:
        return "QUARANTINE", "COMPOSITION_TOTAL_MISMATCH"

    return "CURATED", ""


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_source(path):
    with path.open("r", encoding="cp1252", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        headers = [h.strip().lstrip("\ufeff") for h in (reader.fieldnames or [])]
        rows = list(reader)
    return headers, rows


def write_csv(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not records:
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(records[0].keys()),
            extrasaction="ignore",
            lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(records)


def build(repo_root):
    repo = Path(repo_root).resolve()
    raw = repo / "data" / "raw" / "minam"
    staging = repo / "data" / "staging" / "minam"
    curated = repo / "data" / "curated" / "official"
    quarantine = repo / "data" / "quarantine" / "minam"
    qa = repo / "data" / "qa" / "minam"

    for directory in (staging, curated, quarantine, qa):
        directory.mkdir(parents=True, exist_ok=True)

    report = {
        "module": "cruza-data",
        "version": "1.1.0",
        "status": "PASS",
        "policy": {
            "raw_modified": False,
            "imputation": False,
            "data_class": "OFICIAL_ESTIMADO",
            "target_ubigeos": sorted(TARGET)
        },
        "sources": [],
        "summary": {},
        "warnings": [],
        "errors": []
    }

    datasets = {}
    all_quarantine = []
    total_staging = 0
    total_curated = 0
    total_local = 0
    total_outside = 0

    for spec in SOURCES:
        print("\nProcesando capas:", spec["id"])

        path = raw / spec["file"]

        if not path.exists():
            report["errors"].append(f"{spec['id']}: archivo raw no encontrado.")
            continue

        actual_hash = file_hash(path)
        if actual_hash != spec["hash"]:
            report["errors"].append(f"{spec['id']}: SHA-256 incorrecto.")
            continue

        headers, rows = read_source(path)

        ubigeo_col = get_field(headers, "UBIGEO")
        year_col = get_field(headers, spec["year"])
        value_col = get_field(headers, spec["value"])

        if not ubigeo_col or not year_col or not value_col:
            report["errors"].append(f"{spec['id']}: faltan columnas esenciales.")
            continue

        category_cols = []
        if spec["id"] == "SRC-03":
            category_cols = [
                h for h in headers
                if normalize_name(h).startswith("qresiduos")
                and normalize_name(h) != normalize_name("QRESIDUOS_DOM")
                and not normalize_name(h).endswith("num")
            ]

        seen = set()
        staged = []
        curated_rows = []
        quarantined_rows = []
        local_count = 0
        duplicate_count = 0
        invalid_keys = 0
        outside_count = 0

        for row_number, row in enumerate(rows, start=2):
            ubigeo = normalize_ubigeo(row.get(ubigeo_col))
            year = parse_year(row.get(year_col))
            is_local = ubigeo in TARGET

            if is_local:
                local_count += 1
            else:
                outside_count += 1

            reason = ""
            status = "OUT_OF_SCOPE"

            if not ubigeo or year is None:
                status = "QUARANTINE"
                reason = "INVALID_UBIGEO_OR_YEAR"
                invalid_keys += 1
            else:
                key = (ubigeo, year)
                if key in seen:
                    status = "QUARANTINE"
                    reason = "DUPLICATE_UBIGEO_YEAR"
                    duplicate_count += 1
                else:
                    seen.add(key)

                    if is_local:
                        if spec["id"] == "SRC-01":
                            status, reason = classify_src01(
                                ubigeo, year, row.get(value_col)
                            )
                        elif spec["id"] == "SRC-02":
                            status, reason = classify_src02(
                                row.get(value_col)
                            )
                        else:
                            status, reason = classify_src03(
                                year,
                                row.get(value_col),
                                [row.get(c) for c in category_cols]
                            )

            record = dict(row)
            record.update({
                "source_id": spec["id"],
                "source_row": row_number,
                "record_id": f"{spec['id']}:{ubigeo or 'NA'}:{year or 'NA'}:{row_number}",
                "ubigeo_original": row.get(ubigeo_col, ""),
                "ubigeo6": ubigeo or "",
                "year": year or "",
                "data_class": "OFICIAL_ESTIMADO",
                "unit": spec["unit"],
                "source_file": spec["file"],
                "source_sha256": actual_hash,
                "record_status": status,
                "quarantine_reason": reason
            })

            staged.append(record)

            if status == "CURATED" and is_local:
                curated_rows.append(record)
            elif status == "QUARANTINE":
                quarantined_rows.append(record)
                if is_local:
                    all_quarantine.append({
                        "source_id": spec["id"],
                        "record_id": record["record_id"],
                        "reason": reason,
                        "source_row": row_number,
                        "ubigeo6": ubigeo,
                        "year": year,
                        "raw_record": dict(row)
                    })

        write_csv(staging / spec["output"], staged)
        write_csv(curated / spec["output"], curated_rows)

        if local_count != spec["local"]:
            report["errors"].append(
                f"{spec['id']}: filas locales {local_count}; "
                f"esperadas {spec['local']}."
            )

        if len(rows) != spec["national"]:
            report["errors"].append(
                f"{spec['id']}: filas nacionales {len(rows)}; "
                f"esperadas {spec['national']}."
            )

        if duplicate_count or invalid_keys:
            report["errors"].append(
                f"{spec['id']}: duplicados={duplicate_count}, "
                f"claves inválidas={invalid_keys}."
            )

        result = {
            "source_id": spec["id"],
            "sha256": actual_hash,
            "national_rows": len(rows),
            "local_rows": local_count,
            "staging_rows": len(staged),
            "curated_rows": len(curated_rows),
            "quarantined_rows": len(quarantined_rows),
            "outside_scope_rows": outside_count,
            "duplicate_keys": duplicate_count,
            "invalid_keys": invalid_keys,
            "status": "PASS"
        }

        report["sources"].append(result)
        datasets[spec["id"]] = {
            "headers": headers,
            "value_col": value_col,
            "curated": curated_rows
        }

        total_staging += len(staged)
        total_curated += len(curated_rows)
        total_local += local_count
        total_outside += outside_count

        print(
            f"{spec['id']}: staging={len(staged)}, "
            f"curated={len(curated_rows)}, "
            f"quarantine={len(quarantined_rows)}"
        )

    # Reconciliación de generación municipal SRC-01 vs SRC-02.
    reconciliation = []

    if "SRC-01" in datasets and "SRC-02" in datasets:
        maps = {}

        for sid in ("SRC-01", "SRC-02"):
            item = datasets[sid]
            value_col = item["value_col"]
            maps[sid] = {
                (r["ubigeo6"], int(r["year"])): parse_number(r.get(value_col))
                for r in item["curated"]
                if r["year"] and r["ubigeo6"]
            }

        common = sorted(set(maps["SRC-01"]) & set(maps["SRC-02"]))

        for key in common:
            a = maps["SRC-01"][key]
            b = maps["SRC-02"][key]
            difference = abs(a - b) if a is not None and b is not None else None

            reconciliation.append({
                "ubigeo6": key[0],
                "year": key[1],
                "src01_t_year": str(a) if a is not None else "",
                "src02_t_year": str(b) if b is not None else "",
                "difference_t_year": str(difference) if difference is not None else "",
                "status": (
                    "MATCH"
                    if difference is not None and difference <= Decimal("0.01")
                    else "REVIEW"
                )
            })

        write_csv(
            qa / "src01_src02_reconciliation.csv",
            reconciliation
        )

        mismatches = sum(1 for r in reconciliation if r["status"] != "MATCH")

        report["summary"]["reconciliation"] = {
            "matched_keys": len(common),
            "expected_keys": 18,
            "mismatches": mismatches
        }

        if len(common) != 18 or mismatches:
            report["warnings"].append(
                "Reconciliación SRC-01/SRC-02 requiere revisión."
            )

    # Cuarentena en JSONL para conservar la estructura original de cada fuente.
    quarantine_path = quarantine / "quarantined_records.jsonl"
    with quarantine_path.open("w", encoding="utf-8", newline="\n") as stream:
        for item in all_quarantine:
            stream.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")

    if any(x["source_id"] == "SRC-01" for x in all_quarantine):
        report["warnings"].append(
            "SRC-01: anomalías 2014/2017 aisladas sin corregir."
        )

    if any(x["source_id"] == "SRC-03" for x in all_quarantine):
        report["warnings"].append(
            "SRC-03: composición 2024 aislada por inconsistencia de unidad."
        )

    report["summary"].update({
        "national_staging_rows": total_staging,
        "local_source_rows": total_local,
        "curated_local_rows": total_curated,
        "quarantined_local_rows": len(all_quarantine),
        "outside_scope_rows": total_outside
    })

    if report["errors"]:
        report["status"] = "FAIL"
    elif report["warnings"]:
        report["status"] = "PASS_WITH_WARNINGS"

    (qa / "layers_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    markdown = [
        "# CRUZA-DATA · Capas de datos",
        "",
        f"**Estado:** {report['status']}",
        "",
        "| Fuente | Nacional | Local | Curated | Quarantine |",
        "|---|---:|---:|---:|---:|"
    ]

    for item in report["sources"]:
        markdown.append(
            f"| {item['source_id']} | {item['national_rows']} | "
            f"{item['local_rows']} | {item['curated_rows']} | "
            f"{item['quarantined_rows']} |"
        )

    markdown += ["", "## Advertencias"]
    markdown += [f"- {w}" for w in report["warnings"]] or ["- Ninguna."]
    markdown += ["", "## Errores"]
    markdown += [f"- {e}" for e in report["errors"]] or ["- Ninguno."]

    (qa / "layers_report.md").write_text(
        "\n".join(markdown), encoding="utf-8"
    )

    print("\n=== CRUZA-DATA F1.1 ===")
    print(json.dumps(report["summary"], indent=2, ensure_ascii=False))
    print("Estado:", report["status"])
    print("Reporte:", qa / "layers_report.md")

    return 1 if report["errors"] else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True)
    args = parser.parse_args()
    raise SystemExit(build(args.repo_root))