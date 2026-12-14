#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""Проверка целостности учебного пакета «ИИ-диспетчер».

Запуск:
    python tools/qa.py
    python D:\itотдел\college-ai-project\tools\qa.py

Код возврата: 0 — всё ОК (без FAIL), 1 — есть хотя бы один FAIL.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

# Корень проекта: .../college-ai-project
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BUILD = ROOT / "build"

results: list[tuple[str, str]] = []


def ok(msg: str) -> None:
    results.append(("OK", msg))


def fail(msg: str) -> None:
    results.append(("FAIL", msg))


def warn(msg: str) -> None:
    results.append(("WARN", msg))


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def load_json(path: Path) -> Any | None:
    if not path.exists():
        fail(f"Файл не найден: {rel(path)}")
        return None
    try:
        raw = path.read_bytes()
    except Exception as e:
        fail(f"Не удалось прочитать {rel(path)}: {e}")
        return None
    # Допускаем UTF-8 с BOM, но фиксируем как предупреждение.
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    try:
        text = raw.decode("utf-8-sig")
    except Exception as e:
        fail(f"Не удалось декодировать UTF-8 в {rel(path)}: {e}")
        return None
    try:
        obj = json.loads(text)
    except Exception as e:
        fail(f"Невалидный JSON в {rel(path)}: {e}")
        return None
    if had_bom:
        warn(f"{rel(path)}: файл сохранён с UTF-8 BOM (лучше без BOM)")
    return obj


def is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""


def check_required_files() -> dict[str, Any | None]:
    required = [
        DATA / "meta.json",
        DATA / "theory-01.json",
        DATA / "theory-02.json",
        DATA / "theory-03.json",
        DATA / "theory-04.json",
        DATA / "station-01.json",
        DATA / "station-02.json",
        DATA / "station-03.json",
        DATA / "station-04.json",
        DATA / "station-05.json",
        DATA / "quiz.json",
    ]
    loaded: dict[str, Any | None] = {}
    for path in required:
        obj = load_json(path)
        loaded[path.name] = obj
        if obj is not None:
            ok(f"Файл найден и JSON валиден: {rel(path)}")
    return loaded


def check_theory(name: str, obj: Any | None) -> None:
    if obj is None:
        return
    if not isinstance(obj, dict):
        fail(f"{name}: ожидается JSON-объект")
        return
    title = obj.get("title")
    points = obj.get("points")
    takeaway = obj.get("takeaway")

    if is_nonempty_str(title):
        ok(f"{name}: title заполнен")
    else:
        fail(f"{name}: отсутствует или пустой title")

    if isinstance(points, list) and 3 <= len(points) <= 5:
        ok(f"{name}: points содержит {len(points)} пунктов (3–5)")
    else:
        n = len(points) if isinstance(points, list) else "не список"
        fail(f"{name}: points должен быть списком из 3–5 пунктов (сейчас: {n})")

    if is_nonempty_str(takeaway):
        ok(f"{name}: takeaway заполнен")
    else:
        fail(f"{name}: отсутствует или пустой takeaway")


def get_questions(obj: Any) -> list[Any] | None:
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for key in ("questions", "items"):
            val = obj.get(key)
            if isinstance(val, list):
                return val
    return None


def check_station(name: str, obj: Any | None) -> int:
    """Возвращает сумму баллов станции (0 если не удалось проверить)."""
    if obj is None:
        return 0
    if not isinstance(obj, dict):
        fail(f"{name}: ожидается JSON-объект")
        return 0

    questions = obj.get("questions")
    if not isinstance(questions, list):
        fail(f"{name}: поле questions отсутствует или не список")
        return 0

    if len(questions) == 4:
        ok(f"{name}: 4 вопроса")
    else:
        fail(f"{name}: ожидается 4 вопроса, найдено {len(questions)}")

    points_sum = 0
    for i, q in enumerate(questions, start=1):
        qid = q.get("id", f"#{i}") if isinstance(q, dict) else f"#{i}"
        if not isinstance(q, dict):
            fail(f"{name}/{qid}: вопрос должен быть объектом")
            continue

        pts = q.get("points")
        if isinstance(pts, (int, float)) and not isinstance(pts, bool):
            points_sum += float(pts)
        else:
            fail(f"{name}/{qid}: поле points отсутствует или не число")

        qtype = q.get("type")
        if qtype == "choice":
            answer = q.get("answer")
            options = q.get("options")
            if isinstance(answer, str) and answer.strip().upper() in {"A", "B", "C", "D"}:
                ok(f"{name}/{qid}: answer choice = {answer.strip().upper()}")
            else:
                fail(f"{name}/{qid}: answer choice должен быть A/B/C/D (сейчас: {answer!r})")
            if isinstance(options, list) and 3 <= len(options) <= 4:
                ok(f"{name}/{qid}: options {len(options)} шт. (3–4)")
            else:
                n = len(options) if isinstance(options, list) else "не список"
                fail(f"{name}/{qid}: options должно быть 3–4 (сейчас: {n})")
        elif qtype == "short":
            answer_key = q.get("answer_key")
            if isinstance(answer_key, list) and len(answer_key) > 0 and any(
                is_nonempty_str(x) for x in answer_key
            ):
                ok(f"{name}/{qid}: answer_key заполнен")
            else:
                fail(f"{name}/{qid}: answer_key пустой или отсутствует")
        else:
            fail(f"{name}/{qid}: неизвестный тип вопроса {qtype!r}")

    total = obj.get("total")
    # Нормализуем сумму к int если целая
    points_sum_display: int | float = int(points_sum) if points_sum.is_integer() else points_sum
    if isinstance(total, (int, float)) and not isinstance(total, bool):
        if points_sum == float(total):
            ok(f"{name}: сумма points ({points_sum_display}) == total ({total})")
        else:
            fail(f"{name}: сумма points ({points_sum_display}) != total ({total})")
        if float(total) == 18:
            ok(f"{name}: total == 18")
        else:
            fail(f"{name}: total должен быть 18 (сейчас: {total})")
    else:
        fail(f"{name}: поле total отсутствует или не число")

    return int(points_sum) if points_sum.is_integer() else 0


def check_quiz(obj: Any | None) -> int:
    """Возвращает сумму баллов квиза."""
    if obj is None:
        return 0
    questions = get_questions(obj)
    if questions is None:
        fail("quiz.json: не найден список вопросов (ожидается список или объект с questions/items)")
        return 0

    if len(questions) == 10:
        ok(f"quiz.json: 10 вопросов")
    else:
        fail(f"quiz.json: ожидается 10 вопросов, найдено {len(questions)}")

    points_sum = 0
    for i, q in enumerate(questions, start=1):
        qid = q.get("id", f"#{i}") if isinstance(q, dict) else f"#{i}"
        if not isinstance(q, dict):
            fail(f"quiz/{qid}: вопрос должен быть объектом")
            continue
        pts = q.get("points")
        if pts == 1:
            ok(f"quiz/{qid}: points == 1")
            points_sum += 1
        else:
            fail(f"quiz/{qid}: points должен быть 1 (сейчас: {pts!r})")
            if isinstance(pts, (int, float)) and not isinstance(pts, bool):
                points_sum += int(pts)

        answer = q.get("answer")
        if isinstance(answer, str) and answer.strip().upper() in {"A", "B", "C", "D"}:
            ok(f"quiz/{qid}: answer = {answer.strip().upper()}")
        else:
            fail(f"quiz/{qid}: answer должен быть A/B/C/D (сейчас: {answer!r})")
    return points_sum


def check_orders() -> None:
    path = DATA / "orders.csv"
    if not path.exists():
        fail(f"Файл не найден: {rel(path)}")
        return
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    except Exception as e:
        fail(f"Не удалось прочитать {rel(path)}: {e}")
        return

    ok(f"Файл найден: {rel(path)}")

    # 20 строк
    if len(rows) == 20:
        ok(f"orders.csv: 20 строк данных")
    else:
        fail(f"orders.csv: ожидается 20 строк данных, найдено {len(rows)}")

    # 4 опоздания (по статусу)
    late_count = 0
    for row in rows:
        status = (row.get("status") or "").strip().casefold()
        if "опоздан" in status:
            late_count += 1
    if late_count == 4:
        ok(f"orders.csv: опозданий = 4")
    else:
        fail(f"orders.csv: ожидается 4 опоздания, найдено {late_count}")

    # 3 перегруза (>1500)
    overload_count = 0
    bad_weights: list[str] = []
    for row in rows:
        raw = (row.get("weight_kg") or "").strip()
        try:
            weight = float(raw.replace(",", "."))
        except Exception:
            bad_weights.append(raw)
            continue
        if weight > 1500:
            overload_count += 1
    if bad_weights:
        warn(f"orders.csv: не удалось разобрать вес в строках: {bad_weights!r}")
    if overload_count == 3:
        ok(f"orders.csv: перегрузов (>1500) = 3")
    else:
        fail(f"orders.csv: ожидается 3 перегруза (>1500), найдено {overload_count}")

    # 2 дубля по city+date+weight
    key_counts: dict[tuple[str, str, str], int] = {}
    for row in rows:
        key = (
            (row.get("city") or "").strip(),
            (row.get("date") or "").strip(),
            (row.get("weight_kg") or "").strip(),
        )
        key_counts[key] = key_counts.get(key, 0) + 1
    duplicate_rows = sum(count for count in key_counts.values() if count > 1)
    duplicate_groups = sum(1 for count in key_counts.values() if count > 1)
    if duplicate_rows == 2:
        ok(f"orders.csv: дублей по city+date+weight = 2 (групп: {duplicate_groups})")
    else:
        fail(
            f"orders.csv: ожидается 2 дубля по city+date+weight, найдено {duplicate_rows} "
            f"(групп: {duplicate_groups})"
        )


def check_build() -> None:
    path = BUILD / "index.html"
    if not path.exists():
        fail(f"Файл не найден: {rel(path)}")
        return
    try:
        text = path.read_text(encoding="utf-8")
    except Exception as e:
        fail(f"Не удалось прочитать {rel(path)}: {e}")
        return

    ok(f"Файл найден: {rel(path)}")

    checks = [
        ("window.EXAM_DATA", "window.EXAM_DATA"),
        ("#timer", 'id="timer"'),
        ("#progress-fill", 'id="progress-fill"'),
    ]
    for label, needle in checks:
        if needle in text:
            ok(f"build/index.html: содержит {label}")
        else:
            fail(f"build/index.html: не найдено {label}")


def print_report(station_total: int, quiz_total: int) -> int:
    for level, msg in results:
        print(f"[{level}] {msg}")

    total = station_total + quiz_total
    print()
    print("=== ИТОГ ===")
    print(f"Сумма баллов станций: {station_total}")
    print(f"Сумма баллов квиза: {quiz_total}")
    print(f"Максимум баллов (станции+квиз): {total}")

    if station_total == 90:
        ok_msg = "Станции дают 90 баллов."
        print(f"[OK] {ok_msg}")
    else:
        warn_msg = f"Станции дают {station_total} баллов (ожидалось 90)."
        print(f"[WARN] {warn_msg}")
        results.append(("WARN", warn_msg))

    if quiz_total == 10:
        print("[OK] Квиз даёт 10 баллов.")
    else:
        print(f"[WARN] Квиз даёт {quiz_total} баллов (ожидалось 10).")
        results.append(("WARN", f"Квиз даёт {quiz_total} баллов (ожидалось 10)."))

    if total == 100:
        print("[OK] Максимум баллов = 100 (90 станции + 10 квиз).")
    else:
        print(f"[WARN] Максимум баллов = {total}, ожидалось 100 (90 станции + 10 квиз).")
        results.append(("WARN", f"Максимум баллов = {total}, ожидалось 100."))

    fails = sum(1 for level, _ in results if level == "FAIL")
    warns = sum(1 for level, _ in results if level == "WARN")
    oks = sum(1 for level, _ in results if level == "OK")
    print()
    print(f"Итого: OK={oks}, WARN={warns}, FAIL={fails}")
    return 1 if fails > 0 else 0


def main() -> int:
    # Настройка вывода в UTF-8 для Windows-консоли
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    print("Проверка проекта: college-ai-project")
    print(f"Корень: {ROOT}")
    print()

    loaded = check_required_files()

    # Теория
    for name in ("theory-01.json", "theory-02.json", "theory-03.json", "theory-04.json"):
        check_theory(name, loaded.get(name))

    # Станции
    station_total = 0
    for name in (
        "station-01.json",
        "station-02.json",
        "station-03.json",
        "station-04.json",
        "station-05.json",
    ):
        station_total += check_station(name, loaded.get(name))

    # Квиз
    quiz_total = check_quiz(loaded.get("quiz.json"))

    # CSV и сборка
    check_orders()
    check_build()

    return print_report(station_total, quiz_total)


if __name__ == "__main__":
    sys.exit(main())

