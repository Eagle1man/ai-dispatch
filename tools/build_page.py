#!/usr/bin/env python3
"""Сборка страницы практического урока из JSON-данных.

Читает data/meta.json, theory-01..04.json, station-01..05.json, quiz.json
и собирает build/index.html со встроенным window.EXAM_DATA.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
BUILD_DIR = ROOT / "build"
OUT_FILE = BUILD_DIR / "index.html"

THEORY_FILES = [f"theory-{i:02d}.json" for i in range(1, 5)]
STATION_FILES = [f"station-{i:02d}.json" for i in range(1, 6)]
QUIZ_FILE = "quiz.json"
META_FILE = "meta.json"


def die(message: str) -> None:
    """Печатает понятную ошибку и завершает работу."""
    print(f"ОШИБКА: {message}", file=sys.stderr)
    sys.exit(1)


def warn(message: str) -> None:
    """Печатает предупреждение."""
    print(f"ПРЕДУПРЕЖДЕНИЕ: {message}", file=sys.stderr)


def load_json(name: str) -> object:
    """Загружает JSON-файл из каталога data с понятной ошибкой."""
    path = DATA_DIR / name
    if not path.exists():
        die(f"не найден файл данных: {path}")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        die(f"не удалось прочитать файл {path}: {exc}")
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        die(f"некорректный JSON в файле {path}: {exc}")
    return None  # недостижимо


def esc(value: object) -> str:
    """Экранирует значение для безопасной вставки в HTML."""
    return html.escape(str(value), quote=True)


def require_keys(obj: dict, keys: list[str], context: str) -> None:
    """Проверяет наличие обязательных ключей."""
    for key in keys:
        if key not in obj:
            die(f"в {context} отсутствует обязательное поле '{key}'")


def render_brand(meta: dict) -> str:
    require_keys(meta, ["title", "org", "course"], "meta.json")
    title = esc(meta["title"])
    org = esc(meta["org"])
    course = esc(meta["course"])
    return (
        '<div class="brand">'
        f'<div class="brand-title">{title}</div>'
        f'<div class="brand-org">{org}</div>'
        f'<div class="brand-course">{course}</div>'
        "</div>"
    )


def render_legend(meta: dict) -> str:
    legend = meta.get("legend", [])
    if isinstance(legend, str):
        items = [legend] if legend.strip() else []
    elif isinstance(legend, list):
        items = [str(x) for x in legend]
    else:
        items = [str(legend)]
    lis = "".join(f"<li>{esc(item)}</li>" for item in items)
    return f'<div class="legend"><ul>{lis}</ul></div>'


def render_timer(meta: dict) -> str:
    minutes = meta.get("duration_minutes", 90)
    try:
        minutes_int = int(minutes)
    except (TypeError, ValueError):
        minutes_int = 90
        warn(f"некорректное значение duration_minutes в meta.json: {minutes!r}, используется 90")
    label = f"{minutes_int:02d}:00"
    return f'<div class="timer" id="timer">{esc(label)}</div>'


def render_nav(theories: list[dict], stations: list[dict], quiz: list[dict]) -> str:
    links: list[str] = []
    for i, theory in enumerate(theories, start=1):
        title = esc(theory.get("title", f"Теория {i}"))
        links.append(
            f'<a class="nav-link" href="#theory-{i}">{esc(str(i))}. {title}</a>'
        )
    for i, station in enumerate(stations, start=1):
        title = esc(station.get("title", f"Станция {i}"))
        links.append(
            f'<a class="nav-link" href="#station-{i}">Станция {i}. {title}</a>'
        )
    quiz_label = "Квиз"
    if quiz:
        quiz_label = f"Квиз ({len(quiz)} вопросов)"
    links.append(f'<a class="nav-link" href="#quiz">{esc(quiz_label)}</a>')
    return '<nav class="nav">' + "".join(links) + "</nav>"

def render_theory(theory: dict, index: int) -> str:
    require_keys(theory, ["id", "title", "lead", "points", "example", "takeaway"], f"theory-{index:02d}.json")
    tid = esc(theory["id"])
    title = esc(theory["title"])
    lead = esc(theory["lead"])
    example = esc(theory["example"])
    takeaway = esc(theory["takeaway"])
    points = theory.get("points", [])
    if not isinstance(points, list):
        die(f"в theory-{index:02d}.json поле 'points' должно быть списком")
    points_html = "".join(f"<li>{esc(point)}</li>" for point in points)
    return (
        f'<section class="theory-section" id="theory-{index}">'
        f'<article class="theory-card" data-id="{tid}">'
        f"<h2>{esc(str(index))}. {title}</h2>"
        f'<p class="lead">{lead}</p>'
        f"<ul>{points_html}</ul>"
        f'<p class="example"><strong>Пример:</strong> {example}</p>'
        f'<p class="takeaway"><strong>Запомнить:</strong> {takeaway}</p>'
        "</article>"
        "</section>"
    )


def render_question(question: dict, context: str) -> str:
    require_keys(question, ["id", "text", "type", "points"], context)
    qid = esc(question["id"])
    text = esc(question["text"])
    hint = esc(question.get("hint", ""))
    qtype = str(question.get("type", "")).strip().lower()
    points = question.get("points", 0)

    parts: list[str] = []
    parts.append(f'<div class="q" data-qid="{qid}" data-points="{esc(points)}">')
    parts.append(f'<p class="q-text">{text}</p>')
    if hint:
        parts.append(f'<p class="hint">Подсказка: {hint}</p>')
    else:
        parts.append('<p class="hint"></p>')

    if qtype == "short":
        parts.append(
            f'<textarea class="q-input" name="{qid}" rows="3" '
            f'placeholder="Введите ответ"></textarea>'
        )
    elif qtype == "choice":
        options = question.get("options", [])
        if not isinstance(options, list) or not options:
            die(f"в {context} вопрос {question.get('id', '?')} типа choice должен содержать непустой список options")
        parts.append('<div class="q-options">')
        for opt in options:
            opt_text = str(opt)
            # Извлекаем букву ответа вида "A) ..." / "A. ..."
            letter = ""
            if len(opt_text) >= 1 and opt_text[0].isalpha():
                # берём ведущую латинскую/русскую букву/символ до ) или .
                for sep in (")", ".", ":"):
                    if sep in opt_text[:4]:
                        letter = opt_text.split(sep, 1)[0].strip()
                        break
            if not letter:
                letter = opt_text.strip()[:1]
            value = esc(letter)
            opt_id = esc(f"{question['id']}-{letter}")
            parts.append(
                f'<label class="choice-opt" for="{opt_id}">'
                f'<input type="radio" id="{opt_id}" name="{qid}" value="{value}"> '
                f'<span class="choice-text">{esc(opt_text)}</span>'
                "</label>"
            )
        parts.append("</div>")
    else:
        die(f"в {context} вопрос {question.get('id', '?')} имеет неизвестный тип '{qtype}' (ожидается short или choice)")

    parts.append(f'<button type="button" class="check-btn" data-qid="{qid}">Проверить</button>')
    parts.append(f'<div class="q-feedback" data-qid="{qid}"></div>')
    parts.append("</div>")
    return "".join(parts)

def render_station(station: dict, index: int) -> tuple[str, int, int]:
    context = f"station-{index:02d}.json"
    require_keys(station, ["id", "title", "goal", "brief", "questions", "total"], context)
    sid = esc(station["id"])
    title = esc(station["title"])
    goal = esc(station["goal"])
    brief = esc(station["brief"])
    data_ref = station.get("data_ref")
    questions = station.get("questions", [])
    if not isinstance(questions, list):
        die(f"в {context} поле 'questions' должно быть списком")

    total_declared = station.get("total", 0)
    points_sum = 0
    q_parts: list[str] = []
    for qi, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            die(f"в {context} вопрос #{qi} должен быть объектом")
        q_parts.append(render_question(question, f"{context}, вопрос #{qi}"))
        try:
            points_sum += int(question.get("points", 0))
        except (TypeError, ValueError):
            die(f"в {context} вопрос {question.get('id', qi)} имеет некорректное значение points")

    try:
        total_int = int(total_declared)
    except (TypeError, ValueError):
        die(f"в {context} поле 'total' должно быть целым числом")
        total_int = 0

    if points_sum != total_int:
        warn(
            f"{context} ({station.get('id', '?')}): сумма баллов вопросов ({points_sum}) "
            f"не совпадает с total ({total_int})"
        )

    data_note = ""
    if data_ref:
        data_note = f'<p class="data-note">Данные: <code>{esc(data_ref)}</code></p>'
    else:
        data_note = '<p class="data-note">Данные: не требуются</p>'

    deliverable = station.get("deliverable")
    deliverable_html = ""
    if deliverable:
        deliverable_html = f'<p class="deliverable"><strong>Что сдать:</strong> {esc(deliverable)}</p>'

    html_out = (
        f'<section class="station" id="station-{index}" data-id="{sid}">'
        f"<h2>Станция {index}. {title}</h2>"
        f'<p class="goal"><strong>Цель:</strong> {goal}</p>'
        f'<p class="brief">{brief}</p>'
        f"{data_note}"
        f'<div class="questions">{"".join(q_parts)}</div>'
        f"{deliverable_html}"
        "</section>"
    )
    return html_out, len(questions), points_sum


def render_quiz(quiz: list[dict]) -> tuple[str, int, int]:
    if not isinstance(quiz, list):
        die("quiz.json должен содержать список вопросов")
    q_parts: list[str] = []
    points_sum = 0
    for qi, question in enumerate(quiz, start=1):
        if not isinstance(question, dict):
            die(f"в quiz.json вопрос #{qi} должен быть объектом")
        context = f"quiz.json, вопрос #{qi}"
        # Для квиза допускаем те же типы; по схеме это choice, но обработаем общий случай.
        q_parts.append(render_question(question, context))
        try:
            points_sum += int(question.get("points", 0))
        except (TypeError, ValueError):
            die(f"в quiz.json вопрос {question.get('id', qi)} имеет некорректное значение points")

    html_out = (
        '<section class="quiz-section" id="quiz">'
        "<h2>Итоговый квиз</h2>"
        f'<div class="questions">{"".join(q_parts)}</div>'
        "</section>"
    )
    return html_out, len(quiz), points_sum


def build_exam_data(meta: dict, theories: list[dict], stations: list[dict], quiz: list[dict]) -> str:
    payload = {
        "meta": meta,
        "theory": theories,
        "stations": stations,
        "quiz": quiz,
    }
    # Безопасная вставка в <script>: экранируем </ чтобы не оборвать тег.
    raw = json.dumps(payload, ensure_ascii=False, indent=2)
    return raw.replace("</", "<\\/")

def render_page(meta: dict, theories: list[dict], stations: list[dict], quiz: list[dict]) -> str:
    require_keys(meta, ["title"], "meta.json")
    page_title = esc(meta["title"])

    brand = render_brand(meta)
    legend = render_legend(meta)
    timer = render_timer(meta)
    nav = render_nav(theories, stations, quiz)

    theory_html = "".join(render_theory(t, i) for i, t in enumerate(theories, start=1))

    station_blocks: list[str] = []
    station_questions = 0
    station_points = 0
    for i, station in enumerate(stations, start=1):
        block, q_count, p_sum = render_station(station, i)
        station_blocks.append(block)
        station_questions += q_count
        station_points += p_sum

    quiz_html, quiz_questions, quiz_points = render_quiz(quiz)

    total_questions = station_questions + quiz_questions
    total_points = station_points + quiz_points

    exam_data = build_exam_data(meta, theories, stations, quiz)

    # Важно: пользовательский текст уже экранирован в функциях рендера.
    # Здесь встраиваются только проверенные/экранированные значения и статическая разметка.
    html_out = f"""<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{page_title}</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <div class="app">
    <aside class="sidebar">
      {brand}
      {legend}
      {timer}
      <div class="progress">
        <div class="progress-fill" id="progress-fill"></div>
      </div>
      <div id="progress-text">Прогресс: 0 / {total_questions}</div>
      <div id="score-text">Баллы: 0 / {total_points}</div>
      {nav}
      <div class="sidebar-actions">
        <button type="button" class="btn" id="btn-finish">Завершить</button>
        <button type="button" class="btn" id="btn-reset">Сбросить</button>
      </div>
    </aside>
    <main class="content">
      <header class="page-header">
        <h1>{page_title}</h1>
        <p class="page-subtitle">Практический урок: теория, 5 станций и итоговый квиз.</p>
      </header>

      <section class="theory-block" id="theory">
        <h2 class="section-title">Теория</h2>
        {theory_html}
      </section>

      <section class="stations-block" id="stations">
        <h2 class="section-title">Практические станции</h2>
        {"".join(station_blocks)}
      </section>

      {quiz_html}

      <section id="certificate" class="certificate" hidden>
        <h2>Сертификат</h2>
        <p>Поздравляем, <span id="certificate-name"></span>!</p>
        <p>Вы завершили практический урок «ИИ-диспетчер».</p>
      </section>

      <footer class="footer">
        <p>Учебный материал для практического занятия. Ответы проверяются автоматически, итоговую оценку подтверждает преподаватель.</p>
      </footer>
    </main>
  </div>
  <script>window.EXAM_DATA = {exam_data};</script>
  <script src="app.js"></script>
</body>
</html>
"""
    return html_out


def validate_meta(meta: object) -> dict:
    if not isinstance(meta, dict):
        die("meta.json должен содержать JSON-объект")
    require_keys(meta, ["title", "org", "course"], "meta.json")
    return meta


def load_theories() -> list[dict]:
    theories: list[dict] = []
    for name in THEORY_FILES:
        data = load_json(name)
        if not isinstance(data, dict):
            die(f"{name} должен содержать JSON-объект")
        theories.append(data)
    return theories


def load_stations() -> list[dict]:
    stations: list[dict] = []
    for name in STATION_FILES:
        data = load_json(name)
        if not isinstance(data, dict):
            die(f"{name} должен содержать JSON-объект")
        stations.append(data)
    return stations


def load_quiz() -> list[dict]:
    data = load_json(QUIZ_FILE)
    if not isinstance(data, list):
        die("quiz.json должен содержать JSON-массив (список вопросов)")
    return data


def main() -> None:
    meta = validate_meta(load_json(META_FILE))
    theories = load_theories()
    stations = load_stations()
    quiz = load_quiz()

    page = render_page(meta, theories, stations, quiz)

    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(page, encoding="utf-8")

    total_questions = sum(len(s.get("questions", [])) for s in stations) + len(quiz)
    total_points = 0
    for s in stations:
        for q in s.get("questions", []):
            try:
                total_points += int(q.get("points", 0))
            except (TypeError, ValueError):
                pass
    for q in quiz:
        try:
            total_points += int(q.get("points", 0))
        except (TypeError, ValueError):
            pass

    blocks = len(theories) + len(stations) + (1 if quiz else 0)
    print("Сборка завершена успешно.")
    print(f"Блоков: {blocks} (теория: {len(theories)}, станции: {len(stations)}, квиз: {'1' if quiz else '0'})")
    print(f"Вопросов: {total_questions}")
    print(f"Максимум баллов: {total_points}")
    print(f"Файл: {OUT_FILE}")


if __name__ == "__main__":
    main()
