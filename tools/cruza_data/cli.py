import argparse
import csv
import hashlib
import json
import re
import shutil
import unicodedata

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

TARGET = {"050101", "050110", "050116"}

SOURCES = [
    {
        "id": "SRC-01",
        "filename": "1. Generación Anual de residuos municipal_Distrital_2014_2024.csv",
        "sha256": "7dc01e5a2f6dc13d390298b08e0da434438d8b3545b8b5fa87882cb09e6f6a58",
        "bytes": 1693768,
        "national_rows": 20650,
        "local_rows": 33,
        "year": "PERIODO",
        "value": "QRESIDUOS_MUN",
        "required": ["UBIGEO", "PERIODO", "QRESIDUOS_MUN"],
        "period": "2014-2024",
        "unit": "Toneladas municipales anuales (estimación oficial)",
        "nature": "OFICIAL_ESTIMADO",
        "url": "https://www.datosabiertos.gob.pe/dataset/generaci%C3%B3n-anual-de-residuos-s%C3%B3lidos-municipales-0"
    },
    {
        "id": "SRC-02",
        "filename": "1. Dataset Generación anual de residuos sólidos domiciliarios y municipales.csv",
        "sha256": "ebefab06dccc5c01b9dd1ae7c9c76997b1584f4ebaa1e3d3d250adca7c7b091e",
        "bytes": 1319729,
        "national_rows": 11310,
        "local_rows": 18,
        "year": "ANIO",
        "value": "GENERACION_MUN_TANIO",
        "required": [
            "UBIGEO", "ANIO", "POB_TOTAL_INEI",
            "POB_URBANA_INEI", "POB_RURAL_INEI",
            "GENERACION_PER_CAPITA_DOM",
            "GENERACION_DOM_URBANA_TDIA",
            "GENERACION_MUN_TANIO",
            "GENERACION_MUN_TDIA"
        ],
        "period": "2019-2024",
        "unit": "GPC kg/hab/día; generación t/día y t/año; población personas",
        "nature": "OFICIAL_ESTIMADO",
        "url": "https://www.datosabiertos.gob.pe/dataset/generaci%C3%B3n-anual-de-residuos-s%C3%B3lidos-domiciliarios-y-municipales-ministerio-del-ambiente"
    },
    {
        "id": "SRC-03",
        "filename": "1. DataSet Composición Anual de residuos domiciliarios_Distrital_2019_2024.csv",
        "sha256": "ef969bf07e27275856d2e77396b8bc327bf2fe25229c8f580ea3e953d5df90df",
        "bytes": 2959815,
        "national_rows": 11310,
        "local_rows": 18,
        "year": "PERIODO",
        "value": "QRESIDUOS_DOM",
        "required": ["UBIGEO", "PERIODO", "QRESIDUOS_DOM", "QRESIDUOS_ALIMENTOS"],
        "period": "2019-2024",
        "unit": "Toneladas anuales; composición 2024 en cuarentena",
        "nature": "OFICIAL_ESTIMADO / ESTUDIO",
        "url": "https://www.datosabiertos.gob.pe/dataset/composici%C3%B3n-de-residuos-s%C3%B3lidos-domiciliarios"
    }
]


def norm(value):
    value = unicodedata.normalize("NFKD", str(value))
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-zA-Z0-9]", "", value).lower()


def ubigeo6(value):
    if value is None:
        return None
    value = str(value).strip()
    if value.endswith(".0"):
        value = value[:-2]
    digits = re.sub(r"\D", "", value)
    return digits.zfill(6) if digits and len(digits) <= 6 else digits or None


def year_int(value):
    try:
        return int(Decimal(str(value).strip()))
    except (InvalidOperation, ValueError, TypeError):
        return None


def decimal_value(value):
    if value is None:
        return None
    value = str(value).strip().replace(" ", "")
    if not value:
        return None
    if "," in value and "." not in value:
        value = value.replace(",", ".")
    try:
        return Decimal(value)
    except InvalidOperation:
        return None


def field(headers, name):
    wanted = norm(name)
    for header in headers:
        if norm(header) == wanted:
            return header
    return None


def read_dataset(path, spec):
    with path.open("r", encoding="cp1252", newline="") as stream:
        reader = csv.DictReader(stream, delimiter=";")
        headers = [h.strip().lstrip("\ufeff") for h in (reader.fieldnames or [])]
        rows = list(reader)

    return headers, rows


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description="CRUZA reproducible data pipeline")
    parser.add_argument("command", choices=["run"])
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--source-root", required=True)
    args = parser.parse_args()

    root = Path(args.repo_root).resolve()
    source_root = Path(args.source_root).resolve()

    raw_dir = root / "data" / "raw" / "minam"
    manifest_dir = root / "data" / "manifests"
    qa_dir = root / "data" / "qa" / "minam"

    for directory in (raw_dir, manifest_dir, qa_dir):
        directory.mkdir(parents=True, exist_ok=True)

    report = {
        "module": "cruza-data",
        "version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "target_ubigeos": sorted(TARGET),
        "source_root": str(source_root),
        "source_files": [],
        "cross_checks": [],
        "warnings": [],
        "errors": [],
        "policy": {
            "raw_immutable": True,
            "source_values_modified": False,
            "missing_values_imputed": False,
            "composition_2024": "QUARANTINE",
            "data_class": "OFICIAL_ESTIMADO"
        }
    }

    loaded = {}

    for spec in SOURCES:
        print(f"\nProcesando {spec['id']}...")

        matches = list(source_root.rglob(spec["filename"]))

        if len(matches) != 1:
            message = (
                f"{spec['id']}: se esperaba un archivo exacto; "
                f"encontrados: {len(matches)}"
            )
            report["errors"].append(message)
            print("ERROR:", message)
            continue

        source = matches[0]
        actual_hash = sha256(source)
        actual_bytes = source.stat().st_size
        hash_ok = actual_hash == spec["sha256"]
        bytes_ok = actual_bytes == spec["bytes"]

        try:
            headers, rows = read_dataset(source, spec)
        except Exception as exc:
            report["errors"].append(f"{spec['id']}: lectura fallida: {exc}")
            continue

        normalized_headers = [norm(h) for h in headers]
        duplicate_headers = len(normalized_headers) != len(set(normalized_headers))

        missing_columns = [
            name for name in spec["required"]
            if field(headers, name) is None
        ]

        ubigeo_col = field(headers, "UBIGEO")
        year_col = field(headers, spec["year"])
        value_col = field(headers, spec["value"])

        local = []
        duplicate_keys = []
        missing_keys = []
        seen = set()

        for index, row in enumerate(rows, start=2):
            ubigeo = ubigeo6(row.get(ubigeo_col)) if ubigeo_col else None
            year = year_int(row.get(year_col)) if year_col else None

            if ubigeo in TARGET:
                local.append((row, ubigeo, year))

            if not ubigeo or year is None:
                missing_keys.append(index)
                continue

            key = (ubigeo, year)
            if key in seen:
                duplicate_keys.append(key)
            seen.add(key)

        dataset = {
            "id": spec["id"],
            "filename": spec["filename"],
            "source_path": str(source),
            "sha256_expected": spec["sha256"],
            "sha256_actual": actual_hash,
            "sha256_match": hash_ok,
            "bytes_expected": spec["bytes"],
            "bytes_actual": actual_bytes,
            "bytes_match": bytes_ok,
            "encoding": "cp1252",
            "delimiter": ";",
            "national_rows": len(rows),
            "national_rows_expected": spec["national_rows"],
            "local_rows": len(local),
            "local_rows_expected": spec["local_rows"],
            "headers": headers,
            "missing_required_columns": missing_columns,
            "duplicate_headers": duplicate_headers,
            "duplicate_ubigeo_year_keys": len(duplicate_keys),
            "missing_ubigeo_year_keys": len(missing_keys),
            "period": spec["period"],
            "unit": spec["unit"],
            "nature": spec["nature"],
            "source_url": spec["url"],
            "status": "PASS"
        }

        if not hash_ok:
            report["errors"].append(f"{spec['id']}: SHA-256 no coincide.")
            dataset["status"] = "FAIL"

        if not bytes_ok:
            report["errors"].append(f"{spec['id']}: tamaño no coincide.")
            dataset["status"] = "FAIL"

        if len(rows) != spec["national_rows"]:
            report["errors"].append(f"{spec['id']}: cantidad nacional inesperada.")
            dataset["status"] = "FAIL"

        if len(local) != spec["local_rows"]:
            report["errors"].append(f"{spec['id']}: cantidad local inesperada.")
            dataset["status"] = "FAIL"

        if missing_columns or duplicate_headers:
            report["errors"].append(f"{spec['id']}: esquema incorrecto.")
            dataset["status"] = "FAIL"

        if duplicate_keys or missing_keys:
            report["errors"].append(f"{spec['id']}: claves UBIGEO-año inválidas.")
            dataset["status"] = "FAIL"

        # Copia exacta, solo si el hash original coincide.
        destination = raw_dir / spec["filename"]

        if hash_ok:
            if destination.exists():
                if sha256(destination) != actual_hash:
                    report["errors"].append(
                        f"{spec['id']}: copia raw existente con hash diferente; no sobrescrita."
                    )
                    dataset["status"] = "FAIL"
                else:
                    dataset["raw_copy"] = "EXISTENTE_VERIFICADA"
            else:
                shutil.copy2(source, destination)
                dataset["raw_copy"] = "COPIA_EXACTA"
        else:
            dataset["raw_copy"] = "NO_COPIADA_HASH_INVALIDO"

        # Validación de claves y valores numéricos locales.
        if value_col:
            invalid_numeric = sum(
                1 for row, _, _ in local
                if decimal_value(row.get(value_col)) is None
            )
            dataset["invalid_numeric_values_primary"] = invalid_numeric
            if invalid_numeric:
                report["errors"].append(
                    f"{spec['id']}: valores principales no numéricos."
                )
                dataset["status"] = "FAIL"

        # Anomalías conocidas: conservar, no corregir.
        if spec["id"] == "SRC-01" and value_col:
            anomalies = []
            for row, ubigeo, year in local:
                value = decimal_value(row.get(value_col))
                if year == 2017 and ubigeo in {"050101", "050110"} and value is not None and value < 100:
                    anomalies.append({
                        "ubigeo": ubigeo, "year": year,
                        "value": str(value),
                        "status": "REVIEW_NO_CORRECTION"
                    })
                if year == 2014 and ubigeo == "050116" and value == Decimal("0"):
                    anomalies.append({
                        "ubigeo": ubigeo, "year": year,
                        "value": "0",
                        "status": "AMBIGUOUS_ZERO_NO_CORRECTION"
                    })
            dataset["known_anomalies"] = anomalies
            if anomalies:
                report["warnings"].append(
                    "SRC-01 conserva anomalías 2014/2017 sin corregir."
                )

        # Coherencia entre toneladas anuales y diarias.
        if spec["id"] == "SRC-02":
            checks = []
            pairs = [
                ("GENERACION_MUN_TANIO", "GENERACION_MUN_TDIA"),
                ("GENERACION_DOM_URBANA_TANIO", "GENERACION_DOM_URBANA_TDIA")
            ]
            for annual_name, daily_name in pairs:
                annual_col = field(headers, annual_name)
                daily_col = field(headers, daily_name)
                if annual_col and daily_col:
                    mismatches = 0
                    tested = 0
                    for row, _, _ in local:
                        annual = decimal_value(row.get(annual_col))
                        daily = decimal_value(row.get(daily_col))
                        if annual is None or daily is None:
                            continue
                        tested += 1
                        if abs(annual / Decimal("365") - daily) > Decimal("0.02"):
                            mismatches += 1
                    checks.append({
                        "annual_field": annual_name,
                        "daily_field": daily_name,
                        "tested": tested,
                        "mismatches": mismatches,
                        "rule": "annual_tonnes / 365 ~= daily_tonnes"
                    })
                    if mismatches:
                        report["warnings"].append(
                            f"SRC-02: revisar coherencia {annual_name}/{daily_name}."
                        )
            dataset["unit_consistency_checks"] = checks

        # Composición 2019-2023: suma de categorías frente al total.
        if spec["id"] == "SRC-03":
            period_col = field(headers, "PERIODO")
            total_col = field(headers, "QRESIDUOS_DOM")
            category_cols = [
                h for h in headers
                if norm(h).startswith("qresiduos")
                and norm(h) != norm("QRESIDUOS_DOM")
                and not norm(h).endswith("num")
            ]

            coherent = []
            quarantined = []
            mismatches = []

            for row, ubigeo, year in local:
                if year == 2024:
                    quarantined.append(ubigeo)
                    continue

                if year is None or year < 2019 or year > 2023:
                    continue

                total = decimal_value(row.get(total_col))
                components = [
                    decimal_value(row.get(col))
                    for col in category_cols
                ]
                components = [v for v in components if v is not None]

                if total is None or not components:
                    mismatches.append({
                        "ubigeo": ubigeo,
                        "year": year,
                        "reason": "TOTAL_OR_COMPONENTS_MISSING"
                    })
                    continue

                difference = abs(sum(components, Decimal("0")) - total)

                if difference <= Decimal("0.06"):
                    coherent.append({
                        "ubigeo": ubigeo,
                        "year": year,
                        "difference_tonnes": str(difference)
                    })
                else:
                    mismatches.append({
                        "ubigeo": ubigeo,
                        "year": year,
                        "difference_tonnes": str(difference)
                    })

            dataset["composition_coherence_2019_2023"] = coherent
            dataset["composition_quarantine_2024_rows"] = len(quarantined)
            dataset["composition_category_columns"] = len(category_cols)
            dataset["composition_mismatches"] = mismatches

            if mismatches:
                report["warnings"].append(
                    "SRC-03: hay diferencias en composición 2019-2023."
                )

            if quarantined:
                report["warnings"].append(
                    "SRC-03: composición 2024 permanece en cuarentena."
                )

        loaded[spec["id"]] = {
            "spec": spec,
            "headers": headers,
            "rows": rows,
            "local": local,
            "report": dataset
        }

        report["source_files"].append(dataset)

        print(
            f"{spec['id']}: {dataset['status']} | "
            f"nacional={len(rows)} | local={len(local)} | "
            f"SHA256={'OK' if hash_ok else 'ERROR'}"
        )

    # Comparación de las dos series municipales para 2019-2024.
    if "SRC-01" in loaded and "SRC-02" in loaded:
        a = loaded["SRC-01"]
        b = loaded["SRC-02"]

        a_map = {}
        b_map = {}

        for row, ubigeo, year in a["local"]:
            value = decimal_value(row.get(field(a["headers"], "QRESIDUOS_MUN")))
            if value is not None and year is not None and 2019 <= year <= 2024:
                a_map[(ubigeo, year)] = value

        for row, ubigeo, year in b["local"]:
            value = decimal_value(row.get(field(b["headers"], "GENERACION_MUN_TANIO")))
            if value is not None and year is not None:
                b_map[(ubigeo, year)] = value

        common = sorted(set(a_map) & set(b_map))
        mismatches = [
            {
                "ubigeo": key[0],
                "year": key[1],
                "src01": str(a_map[key]),
                "src02": str(b_map[key]),
                "difference": str(abs(a_map[key] - b_map[key]))
            }
            for key in common
            if abs(a_map[key] - b_map[key]) > Decimal("0.01")
        ]

        cross = {
            "comparison": "SRC-01 QRESIDUOS_MUN vs SRC-02 GENERACION_MUN_TANIO",
            "matched_keys": len(common),
            "expected_keys": 18,
            "mismatches": mismatches,
            "status": "PASS" if len(common) == 18 and not mismatches else "WARN"
        }

        report["cross_checks"].append(cross)

        if cross["status"] != "PASS":
            report["warnings"].append(
                "La comparación de series municipales requiere revisión."
            )

    # Manifiesto: metadatos desconocidos se dejan explícitamente pendientes.
    manifest = {
        "generated_at": report["generated_at"],
        "sources": []
    }

    for dataset in report["source_files"]:
        spec = next(s for s in SOURCES if s["id"] == dataset["id"])
        manifest["sources"].append({
            "source_id": spec["id"],
            "publisher": "Ministerio del Ambiente (MINAM)",
            "filename": spec["filename"],
            "period": spec["period"],
            "nature": spec["nature"],
            "unit": spec["unit"],
            "url": spec["url"],
            "license": "PENDIENTE_VERIFICACION_EN_FICHA_OFICIAL",
            "downloaded_at": None,
            "sha256": dataset["sha256_actual"],
            "encoding": "cp1252",
            "delimiter": ";",
            "raw_path": str(raw_dir / spec["filename"])
        })

    failures = bool(report["errors"])
    report["status"] = "FAIL" if failures else (
        "PASS_WITH_WARNINGS" if report["warnings"] else "PASS"
    )

    manifest_path = manifest_dir / "minam_manifest.json"
    report_path = qa_dir / "qa_report.json"
    markdown_path = qa_dir / "qa_report.md"

    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    lines = [
        "# CRUZA · QA MINAM",
        "",
        f"- Estado: **{report['status']}**",
        f"- Generado: {report['generated_at']}",
        "- Originales modificados: **No**",
        "- Imputaciones: **Ninguna**",
        "",
        "| Fuente | Filas nacionales | Filas locales | SHA-256 | Estado |",
        "|---|---:|---:|---|---|"
    ]

    for item in report["source_files"]:
        lines.append(
            f"| {item['id']} | {item['national_rows']} | "
            f"{item['local_rows']} | "
            f"{'OK' if item['sha256_match'] else 'ERROR'} | "
            f"{item['status']} |"
        )

    lines += ["", "## Advertencias"]
    lines += [f"- {w}" for w in report["warnings"]] or ["- Ninguna."]
    lines += ["", "## Errores"]
    lines += [f"- {e}" for e in report["errors"]] or ["- Ninguno."]
    lines += [
        "",
        "## Política",
        "- SRC-01: anomalías 2014/2017 conservadas.",
        "- SRC-03: composición 2024 en cuarentena.",
        "- No se fabrican datos ni se corrigen valores fuente.",
        "- Licencias y fechas de descarga pendientes de verificar."
    ]

    markdown_path.write_text("\n".join(lines), encoding="utf-8")

    print("\n=== CRUZA-DATA QA ===")
    print("Estado:", report["status"])
    print("Manifiesto:", manifest_path)
    print("Reporte JSON:", report_path)
    print("Reporte Markdown:", markdown_path)
    print("Advertencias:", len(report["warnings"]))
    print("Errores:", len(report["errors"]))

    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())