#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Генератор рабочего листа (DOCX) для практического урока «ИИ-диспетчер».

Читает data/meta.json и data/station-01..05.json, создаёт docs/worksheet.docx.
Устойчив к отсутствующим файлам: выдаёт предупреждение и продолжает работу.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DOCS_DIR = ROOT / "docs"
OUT_PATH = DOCS_DIR / "worksheet.docx"

FONT_NAME = "Times New Roman"
FONT_SIZE = 12
HEADING_SIZE = 16
SUBHEADING_SIZE = 14


def warn(message: str) -> None:
    print(f"[ПРЕДУПРЕЖДЕНИЕ] {message}", file=sys.stderr)


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        warn(f"Файл не найден: {path}")
        return None
    try:
        # utf-8-sig корректно читает и обычный UTF-8, и файлы с BOM
        with path.open("r", encoding="utf-8-sig") as fh:
            return json.load(fh)
    except Exception as exc:  # noqa: BLE001
        warn(f"Не удалось прочитать {path}: {exc}")
        return None


def pick(data: dict[str, Any] | None, keys: list[str], default: Any = "") -> Any:
    if not isinstance(data, dict):
        return default
    for key in keys:
        value = data.get(key)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        return value
    return default


def as_lines(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        lines: list[str] = []
        for item in value:
            if item is None:
                continue
            text = str(item).strip()
            if text:
                lines.append(text)
        return lines
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return []
        # поддержка многострочной строки или разделителя ';'
        if "\n" in text:
            return [line.strip() for line in text.splitlines() if line.strip()]
        return [text]
    text = str(value).strip()
    return [text] if text else []


def set_run_font(run: Any, size: int = FONT_SIZE, bold: bool = False, italic: bool = False) -> None:
    run.font.name = FONT_NAME
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)
    # Для корректного отображения Times New Roman в Word (complex script / eastAsia)
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), FONT_NAME)
    rfonts.set(qn("w:ascii"), FONT_NAME)
    rfonts.set(qn("w:hAnsi"), FONT_NAME)


def set_paragraph_font(paragraph: Any, size: int = FONT_SIZE, bold: bool = False, italic: bool = False) -> None:
    for run in paragraph.runs:
        set_run_font(run, size=size, bold=bold, italic=italic)
    # также задаём стиль по умолчанию для пустых абзацев
    ppr = paragraph._element.get_or_add_pPr()
    rpr = ppr.get_or_add_rPr()
    if rpr is None:
        rpr = OxmlElement("w:rPr")
        ppr.append(rpr)
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), FONT_NAME)
    rfonts.set(qn("w:ascii"), FONT_NAME)
    rfonts.set(qn("w:hAnsi"), FONT_NAME)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(size * 2))
    rpr.append(sz)


def add_paragraph(
    doc: Document,
    text: str = "",
    *,
    size: int = FONT_SIZE,
    bold: bool = False,
    italic: bool = False,
    align: WD_ALIGN_PARAGRAPH | None = None,
    space_before: float = 0,
    space_after: float = 6,
    indent: float | None = None,
    keep_with_next: bool = False,
) -> Any:
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    if indent is not None:
        p.paragraph_format.left_indent = Cm(indent)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    if keep_with_next:
        p.paragraph_format.keepWithNext = True
    if text:
        run = p.add_run(text)
        set_run_font(run, size=size, bold=bold, italic=italic)
    else:
        # пустой абзац с нужным шрифтом
        run = p.add_run("")
        set_run_font(run, size=size, bold=bold, italic=italic)
    return p


def add_heading_line(doc: Document, text: str, size: int = HEADING_SIZE, align: WD_ALIGN_PARAGRAPH | None = WD_ALIGN_PARAGRAPH.CENTER) -> Any:
    return add_paragraph(doc, text, size=size, bold=True, align=align, space_before=2, space_after=6)


def add_subheading(doc: Document, text: str, size: int = SUBHEADING_SIZE) -> Any:
    return add_paragraph(doc, text, size=size, bold=True, space_before=6, space_after=3, keep_with_next=True)


def add_bullet(doc: Document, text: str, level: int = 0) -> Any:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.8 + level * 0.6)
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(f"• {text}")
    set_run_font(run, size=FONT_SIZE)
    return p


def add_empty_lines(doc: Document, count: int = 1, size: int = FONT_SIZE) -> None:
    for _ in range(count):
        add_paragraph(doc, "", size=size, space_before=0, space_after=2)


def add_answer_lines(doc: Document, count: int = 3) -> None:
    for _ in range(count):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run("_" * 95)
        set_run_font(run, size=FONT_SIZE)
        run.font.color.rgb = RGBColor(120, 120, 120)


def set_table_borders(table: Any) -> None:
    tbl = table._tbl
    tbl_pr = tbl.tblPr if tbl.tblPr is not None else tbl.add_tblPr()
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), "4")
        node.set(qn("w:space"), "0")
        node.set(qn("w:color"), "000000")
        borders.append(node)
    tbl_pr.append(borders)


def set_cell_text(cell: Any, text: str, *, size: int = FONT_SIZE, bold: bool = False, align: WD_ALIGN_PARAGRAPH | None = None) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)


def add_info_table(doc: Document, rows: list[tuple[str, str]]) -> None:
    table = doc.add_table(rows=len(rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    # ширины колонок
    for row in table.rows:
        row.cells[0].width = Cm(5)
        row.cells[1].width = Cm(12)
    for i, (label, value) in enumerate(rows):
        set_cell_text(table.rows[i].cells[0], label, bold=True)
        set_cell_text(table.rows[i].cells[1], value)
    doc.add_paragraph()  # небольшой отступ после таблицы


def setup_document(doc: Document) -> None:
    section = doc.sections[0]
    section.page_width = Cm(21.0)   # A4
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.0)
    section.right_margin = Cm(2.0)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(2.0)

    # стиль Normal
    style = doc.styles["Normal"]
    style.font.name = FONT_NAME
    style.font.size = Pt(FONT_SIZE)
    style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT_NAME)
    style._element.rPr.rFonts.set(qn("w:ascii"), FONT_NAME)
    style._element.rPr.rFonts.set(qn("w:hAnsi"), FONT_NAME)


def build_header(doc: Document, meta: dict[str, Any] | None) -> None:
    org = str(pick(meta, ["org", "organization", "institution", "college", "org_name"], "Учебная организация")).strip()
    course = str(pick(meta, ["course", "subject", "discipline", "program"], "Специальность / курс")).strip()
    title = str(pick(meta, ["title", "name", "topic"], "Практический урок: «ИИ-диспетчер»")).strip()
    audience = str(pick(meta, ["audience", "group", "target", "for"], "Студенты колледжа (логистика)")).strip()

    add_heading_line(doc, org, size=SUBHEADING_SIZE, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_heading_line(doc, course, size=SUBHEADING_SIZE, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_paragraph(doc, "")  # отступ
    add_heading_line(doc, "РАБОЧИЙ ЛИСТ", size=HEADING_SIZE, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_heading_line(doc, title, size=SUBHEADING_SIZE, align=WD_ALIGN_PARAGRAPH.CENTER)
    add_paragraph(doc, f"Аудитория: {audience}", size=FONT_SIZE, italic=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)

    add_info_table(
        doc,
        [
            ("ФИО студента", "_" * 55),
            ("Группа", "_" * 55),
            ("Дата", "_" * 55),
        ],
    )


def build_legend_and_rules(doc: Document, meta: dict[str, Any] | None) -> None:
    legend = pick(meta, ["legend", "intro", "description", "context", "scenario"], None)
    rules = pick(meta, ["rules", "instructions", "howto", "guidelines"], None)

    add_subheading(doc, "Легенда")
    legend_lines = as_lines(legend)
    if legend_lines:
        for line in legend_lines:
            add_paragraph(doc, line, size=FONT_SIZE, space_after=4)
    else:
        add_paragraph(
            doc,
            "Вы — стажёр логистической компании. За 90 минут вам нужно пройти 5 станций, "
            "выполнить задания и зафиксировать решения в этом рабочем листе.",
            size=FONT_SIZE,
            space_after=4,
        )

    add_subheading(doc, "Правила работы")
    rule_lines = as_lines(rules)
    if not rule_lines:
        rule_lines = [
            "Работайте по порядку станций, следите за временем (всего 90 минут).",
            "Отвечайте кратко и по делу: опирайтесь на данные, а не на догадки.",
            "Для открытых вопросов запишите решение и короткое обоснование.",
            "Если ИИ предлагает ответ — проверьте факты перед тем, как доверять ему.",
            "Итоговые баллы проставьте в поле «Балл» у каждого вопроса и в таблице самооценки.",
        ]
    for i, rule in enumerate(rule_lines, start=1):
        add_paragraph(doc, f"{i}. {rule}", size=FONT_SIZE, space_after=2)


def question_answer_space(doc: Document, qtype: str) -> None:
    # Для коротких/открытых вопросов — 3 линии, для выбора — 1 линия (для обоснования/ответа)
    if qtype in {"choice", "single", "multi", "select"}:
        add_paragraph(doc, "Ответ / обоснование:", size=FONT_SIZE, italic=True, space_before=2, space_after=2)
        add_answer_lines(doc, count=2)
    else:
        add_paragraph(doc, "Ответ:", size=FONT_SIZE, italic=True, space_before=2, space_after=2)
        add_answer_lines(doc, count=3)


def render_question(doc: Document, index: int, question: dict[str, Any]) -> int:
    qid = str(question.get("id", f"q{index}"))
    text = str(question.get("text", "")).strip() or "(текст вопроса отсутствует)"
    qtype = str(question.get("type", "short")).strip().lower()
    points = question.get("points", "")
    options = question.get("options")

    points_label = f" ({points} балл(ов))" if points != "" and points is not None else ""
    add_paragraph(
        doc,
        f"Вопрос {index} [{qid}]. {text}{points_label}",
        size=FONT_SIZE,
        bold=True,
        space_before=6,
        space_after=3,
        keep_with_next=True,
    )

    if isinstance(options, list) and options:
        add_paragraph(doc, "Варианты:", size=FONT_SIZE, italic=True, space_after=2)
        for opt in options:
            add_paragraph(doc, f"☐ {opt}", size=FONT_SIZE, space_after=1, indent=0.5)

    question_answer_space(doc, qtype)

    # Поле для балла
    points_box = "____"
    points_max = f" / {points}" if points != "" and points is not None else ""
    add_paragraph(doc, f"Балл: {points_box}{points_max}", size=FONT_SIZE, bold=True, space_before=2, space_after=6)

    try:
        return int(points)
    except Exception:  # noqa: BLE001
        return 0


def render_station(doc: Document, station: dict[str, Any], station_number: int) -> int:
    title = str(pick(station, ["title", "name"], f"Станция {station_number}")).strip()
    goal = str(pick(station, ["goal", "objective", "aim"], "")).strip()
    brief = str(pick(station, ["brief", "legend", "description", "story"], "")).strip()
    data_ref = str(pick(station, ["data_ref", "data", "source"], "")).strip()
    deliverable = str(pick(station, ["deliverable", "result", "output"], "")).strip()
    total = station.get("total", "")

    add_subheading(doc, f"Станция {station_number}. {title}", size=SUBHEADING_SIZE)
    if goal:
        add_paragraph(doc, f"Цель: {goal}", size=FONT_SIZE, space_after=3)
    if data_ref:
        add_paragraph(doc, f"Материалы: {data_ref}", size=FONT_SIZE, italic=True, space_after=3)
    if brief:
        add_paragraph(doc, "Краткий брифинг:", size=FONT_SIZE, bold=True, space_after=2)
        add_paragraph(doc, brief, size=FONT_SIZE, space_after=4)

    questions = station.get("questions")
    station_points = 0
    if isinstance(questions, list) and questions:
        for idx, q in enumerate(questions, start=1):
            if isinstance(q, dict):
                station_points += render_question(doc, idx, q)
            else:
                warn(f"Вопрос в станции {station.get('id', station_number)} имеет неверный формат и пропущен.")
    else:
        warn(f"В станции {station.get('id', station_number)} нет вопросов.")
        add_paragraph(doc, "Вопросы отсутствуют. Запишите свои выводы ниже:", size=FONT_SIZE, italic=True)
        add_answer_lines(doc, count=4)
        add_paragraph(doc, "Балл: ____", size=FONT_SIZE, bold=True, space_after=6)

    if deliverable:
        add_paragraph(doc, f"Что сдать по станции: {deliverable}", size=FONT_SIZE, italic=True, space_after=4)

    # Итог по станции
    total_display = total if total != "" and total is not None else (station_points if station_points > 0 else "____")
    add_paragraph(
        doc,
        f"Итого за станцию {station_number}: ______ / {total_display}",
        size=FONT_SIZE,
        bold=True,
        space_before=2,
        space_after=8,
    )
    return station_points


def build_stations(doc: Document) -> int:
    found_any = False
    total_points = 0
    for n in range(1, 6):
        path = DATA_DIR / f"station-{n:02d}.json"
        station = load_json(path)
        if station is None:
            # пропуск без падения (предупреждение уже выдано)
            continue
        if not isinstance(station, dict):
            warn(f"Файл {path} имеет неверный формат (ожидается JSON-объект). Станция пропущена.")
            continue
        found_any = True
        total_points += render_station(doc, station, n)

    if not found_any:
        warn("Не найдено ни одной станции (station-01..05.json). В документ добавлен пустой шаблон.")
        for n in range(1, 6):
            add_subheading(doc, f"Станция {n}. (данные не загружены)", size=SUBHEADING_SIZE)
            add_paragraph(doc, "Цель: ________________________________________", size=FONT_SIZE)
            add_paragraph(doc, "Краткий брифинг:", size=FONT_SIZE, bold=True, space_after=2)
            add_answer_lines(doc, count=2)
            add_paragraph(doc, "Ответ:", size=FONT_SIZE, italic=True, space_after=2)
            add_answer_lines(doc, count=4)
            add_paragraph(doc, "Балл: ____ / ____", size=FONT_SIZE, bold=True, space_after=8)
    return total_points


def build_self_assessment(doc: Document, station_points_hint: int) -> None:
    add_subheading(doc, "Самооценка", size=SUBHEADING_SIZE)
    add_paragraph(
        doc,
        "Оцените свою работу на каждой станции. Впишите баллы и краткий комментарий.",
        size=FONT_SIZE,
        space_after=4,
    )

    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    headers = ["Станция", "Макс. балл", "Мой балл", "Комментарий (что получилось / что было сложно)"]
    for i, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[i], header, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    station_names = [
        "1. Разбор заявок",
        "2. Маршрут из 5 точек",
        "3. Прогноз спроса",
        "4. Промпт для чат-бота",
        "5. Проверка ответа ИИ",
    ]
    for name in station_names:
        row = table.add_row().cells
        set_cell_text(row[0], name)
        set_cell_text(row[1], "", align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell_text(row[2], "", align=WD_ALIGN_PARAGRAPH.CENTER)
        set_cell_text(row[3], "")

    # итоговая строка
    total_row = table.add_row().cells
    set_cell_text(total_row[0], "ИТОГО", bold=True)
    set_cell_text(total_row[1], "", align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_text(total_row[2], "", align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_text(total_row[3], "")

    doc.add_paragraph()
    add_paragraph(doc, "Что я понял(а) о работе ИИ в логистике:", size=FONT_SIZE, bold=True, space_before=4, space_after=2)
    add_answer_lines(doc, count=3)
    add_paragraph(doc, "Что буду делать иначе в следующий раз:", size=FONT_SIZE, bold=True, space_before=4, space_after=2)
    add_answer_lines(doc, count=2)


def build_signature(doc: Document) -> None:
    add_paragraph(doc, "")
    add_subheading(doc, "Подпись", size=SUBHEADING_SIZE)
    sig_table = doc.add_table(rows=2, cols=2)
    sig_table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(sig_table)
    set_cell_text(sig_table.rows[0].cells[0], "Студент (подпись)", bold=True)
    set_cell_text(sig_table.rows[0].cells[1], "________________________ / ________________________")
    set_cell_text(sig_table.rows[1].cells[0], "Преподаватель (подпись)", bold=True)
    set_cell_text(sig_table.rows[1].cells[1], "________________________ / ________________________")
    doc.add_paragraph()
    add_paragraph(
        doc,
        "Примечание: рабочий лист сдаётся в конце занятия вместе с результатами работы на станциях.",
        size=FONT_SIZE - 1,
        italic=True,
        align=WD_ALIGN_PARAGRAPH.LEFT,
        space_after=2,
    )


def build_document() -> Path:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    meta = load_json(DATA_DIR / "meta.json")
    if meta is not None and not isinstance(meta, dict):
        warn("meta.json имеет неверный формат (ожидается JSON-объект). Используются значения по умолчанию.")
        meta = None

    doc = Document()
    setup_document(doc)
    build_header(doc, meta)
    build_legend_and_rules(doc, meta)
    station_points = build_stations(doc)
    build_self_assessment(doc, station_points)
    build_signature(doc)

    doc.save(str(OUT_PATH))
    return OUT_PATH


def main() -> int:
    try:
        out = build_document()
    except Exception as exc:  # noqa: BLE001
        print(f"[ОШИБКА] Не удалось создать рабочий лист: {exc}", file=sys.stderr)
        return 1
    print(f"Готово: {out}")
    print("Файл создан. При отсутствии части исходных данных в документ включены шаблонные блоки.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
