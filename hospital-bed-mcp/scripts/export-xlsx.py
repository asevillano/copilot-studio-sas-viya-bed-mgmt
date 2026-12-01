"""Convierte los CSV de export-data.mjs en un Excel con una hoja por tabla y una hoja de aviso.

Uso: python scripts/export-xlsx.py <carpeta> <AAAA-MM-DD>
"""
import csv
import sys
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

folder, as_of = Path(sys.argv[1]), sys.argv[2]

INT_COLS = {"staffed_beds", "occupied_beds", "admissions", "discharges"}
WIDTHS = {"date": 12, "hospital_id": 12, "service": 18, "column_name": 16, "definition": 95}


def read(name):
    with open(folder / f"{name}_{as_of}.csv", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))
    return rows[0], rows[1:]


def typed(col, value):
    if col == "date":
        return date.fromisoformat(value)
    if col in INT_COLS:
        return int(value)
    if col == "occupancy_pct":
        return float(value)
    return value


def add_table(wb, title, name, header, rows):
    ws = wb.create_sheet(title)
    ws.append(header)
    for row in rows:
        ws.append([typed(c, v) for c, v in zip(header, row)])
    for idx, col in enumerate(header, start=1):
        letter = get_column_letter(idx)
        ws.column_dimensions[letter].width = WIDTHS.get(col, 15)
        for cell in ws[letter][1:]:
            if col == "date":
                cell.number_format = "yyyy-mm-dd"
            elif col == "occupancy_pct":
                cell.number_format = "0.00"
            elif col == "definition":
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    ref = f"A1:{get_column_letter(len(header))}{len(rows) + 1}"
    table = Table(displayName=name, ref=ref)
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(table)
    ws.freeze_panes = "A2"
    return len(rows)


wb = Workbook()
readme = wb.active
readme.title = "Leeme"
hist_header, hist_rows = read("bed_history")
dict_header, dict_rows = read("data_dictionary")
lines = [
    ("Datos sintéticos de la demo de gestión de camas (Copilot Studio + MCP de SAS Viya simulado)", True),
    ("", False),
    (f"Fecha de cierre (as_of): {as_of}", False),
    (f"bed_history: {len(hist_rows)} filas = 3 hospitales x 4 servicios x 90 días", False),
    (f"data_dictionary: {len(dict_rows)} columnas descritas", False),
    ("", False),
    ("AVISO: datos 100 % sintéticos de hospitales ficticios (HOSP-VAL, HOSP-ALI, HOSP-CAS).", True),
    ("No proceden de SAS Viya ni de ningún sistema real. No contienen datos de pacientes.", False),
    ("Son los mismos datos que consulta el agente con query_data y usa score_data para prever.", False),
    ("Si el servidor se reinicia, la fecha de cierre cambia y los datos se regeneran.", False),
]
for text, bold in lines:
    readme.append([text])
    if bold:
        readme.cell(row=readme.max_row, column=1).font = Font(bold=True)
readme.column_dimensions["A"].width = 100

add_table(wb, "bed_history", "bed_history", hist_header, hist_rows)
add_table(wb, "data_dictionary", "data_dictionary", dict_header, dict_rows)

out = folder / f"datos-sinteticos-camas_{as_of}.xlsx"
wb.save(out)
print(out)
