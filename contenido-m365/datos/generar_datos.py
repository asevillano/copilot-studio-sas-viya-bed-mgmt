"""Genera los documentos de SharePoint del caso de gestión de camas (Word y Excel) en datos/salida/SharePoint.

Los Word se convierten desde datos/fuentes/*.md con herramientas/md2docx.js (requiere Node y el paquete docx:
`npm install` en la carpeta herramientas). El Excel de recursos de contingencia se genera con openpyxl.
Uso: python datos/generar_datos.py
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
MD2DOCX = HERE.parent / "herramientas" / "md2docx.js"
CARPETA = "Gestion-de-Camas-HOSP-ALI"
SALIDA = HERE / "salida" / "SharePoint" / CARPETA
AVISO = "DOCUMENTO SINTÉTICO · Hospital HOSP-ALI ficticio · Demo de Copilot Studio y SAS Viya · No contiene datos reales"
CABECERA = PatternFill("solid", fgColor="1F3864")


def documentos():
    rutas = {"01": "Politicas", "02": "Politicas", "03": "Procedimientos"}
    for md in sorted((HERE / "fuentes").glob("*.md")):
        destino = SALIDA / rutas.get(md.name[:2], "") / (md.stem + ".docx")
        destino.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["node", str(MD2DOCX), str(md), str(destino)], check=True,
                       env={**os.environ, "NODE_NO_WARNINGS": "1"})
        print(f"  {destino.relative_to(SALIDA)}")


def hoja(wb, titulo, cabecera, filas, anchos):
    ws = wb.create_sheet(titulo)
    ws.append(cabecera)
    for celda in ws[1]:
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = CABECERA
        celda.alignment = Alignment(vertical="center", wrap_text=True)
    for fila in filas:
        ws.append(fila)
    for i, ancho in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(i)].width = ancho
    ws.freeze_panes = "A2"
    ws.cell(row=ws.max_row + 2, column=1, value=AVISO).font = Font(italic=True, color="7F7F7F")


def recursos():
    wb = Workbook()
    wb.remove(wb.active)
    hoja(wb, "Camas supletorias",
         ["Hospital", "Servicio destino", "Ubicación", "Camas", "Fase", "Requisitos para abrirlas"],
         [["HOSP-ALI", "Medicina Interna", "Planta 5B", 6, "Fase 2",
           "Autorización DM + DE; 1 enfermera y 1 TCAE extra por turno por cada 6 camas; toma de O2 y vacío operativas"],
          ["HOSP-ALI", "Cirugía General", "Planta 3B", 2, "Fase 2", "Autorización DM + DE; dotación proporcional; toma de O2 operativa"],
          ["HOSP-ALI", "Traumatología", "Planta 4A", 2, "Fase 2", "Autorización DM + DE; dotación proporcional; toma de O2 operativa"],
          ["HOSP-ALI", "UCI", "Unidad de Reanimación", 2, "Fase 3", "Autorización de Dirección Gerencia; intensivista de guardia"]],
         [12, 18, 22, 8, 8, 90])
    hoja(wb, "Hospitalización a domicilio",
         ["Concepto", "Valor", "Observaciones"],
         [["Plazas totales", 25, "Área de salud del HOSP-ALI"],
          ["Criterios de inclusión", "", "Paciente estable, cuidador disponible, domicilio en el área y consentimiento"],
          ["Capacidad de refuerzo en contingencia", "Hasta 3 altas a HaD al día", "Según plazas libres; la confirma la jefatura de HaD cada mañana"]],
         [38, 26, 80])
    hoja(wb, "Dotación mínima",
         ["Camas supletorias", "Turno", "Enfermeras extra", "TCAE extra"],
         [[6, "Mañana", 1, 1], [6, "Tarde", 1, 1], [6, "Noche", 1, 1],
          [4, "Cualquiera", "Parte proporcional confirmada por DE", "Parte proporcional confirmada por DE"]],
         [18, 14, 36, 36])
    hoja(wb, "Hospitales de apoyo",
         ["Hospital", "Servicio", "Camas para derivación", "Fase", "Contacto"],
         [["HOSP-VAL", "Medicina Interna", 4, "Fase 3", "Unidad de Gestión de Camas de HOSP-VAL"],
          ["HOSP-CAS", "Medicina Interna", 2, "Fase 3", "Unidad de Gestión de Camas de HOSP-CAS"]],
         [12, 18, 22, 8, 40])
    destino = SALIDA / "Recursos-de-Contingencia-HOSP-ALI.xlsx"
    wb.save(destino)
    print(f"  {destino.relative_to(SALIDA)}")


if __name__ == "__main__":
    SALIDA.mkdir(parents=True, exist_ok=True)
    print(f"Generando en {SALIDA}")
    documentos()
    recursos()
