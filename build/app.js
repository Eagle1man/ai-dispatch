/**
 * app.js — логика страницы практического урока «ИИ-диспетчер».
 * Ванильный JS без библиотек.
 * Работает с разметкой, которую генерирует build_page.py (контракт имён см. в README/задаче).
 */
(function () {
  'use strict';

  // Ключ для сохранения прогресса в localStorage
  var STORAGE_KEY = 'ai-dispatch-progress';

  // Состояние приложения
  var state = {
    remainingSec: 0,        // оставшееся время в секундах
    answers: {},            // ответы пользователя: qid -> значение
    checked: {},            // результат проверки: qid -> { ok, earned }
    finished: false,        // экзамен завершён
    name: ''                // имя для сертификата
  };

  var timerId = null;       // идентификатор setInterval
  var totalSeconds = 0;     // полная длительность в секундах
  var questionIndex = {};   // индекс вопросов: qid -> объект вопроса

  // --- Утилиты ---

  // Безопасное получение элемента по id
  function byId(id) {
    return document.getElementById(id);
  }

  // Нормализация текста: нижний регистр, ё->е, убрать пунктуацию, схлопнуть пробелы
  function normalizeText(str) {
    var s = String(str || '').toLowerCase();
    // Заменяем ё на е
    s = s.replace(/ё/g, 'е');
    // Убираем пунктуацию (оставляем буквы/цифры/пробелы, в т.ч. кириллицу)
    s = s.replace(/[^\p{L}\p{N}\s]+/gu, ' ');
    // Схлопываем пробелы и обрезаем края
    s = s.replace(/\s+/g, ' ').trim();
    return s;
  }

  // Форматирование секунд в MM:SS
  function formatTime(sec) {
    var s = Math.max(0, Math.floor(sec));
    var m = Math.floor(s / 60);
    var rest = s % 60;
    var mm = String(m);
    var ss = String(rest);
    if (mm.length < 2) mm = '0' + mm;
    if (ss.length < 2) ss = '0' + ss;
    return mm + ':' + ss;
  }

  // --- Работа с данными EXAM_DATA ---

  // Получение данных экзамена из window.EXAM_DATA
  function getExamData() {
    return window.EXAM_DATA || { meta: {}, theory: [], stations: [], quiz: [] };
  }

  // Сбор всех вопросов из станций и квиза в один список
  function getAllQuestions() {
    var data = getExamData();
    var list = [];
    var stations = Array.isArray(data.stations) ? data.stations : [];
    for (var i = 0; i < stations.length; i++) {
      var qs = Array.isArray(stations[i].questions) ? stations[i].questions : [];
      for (var j = 0; j < qs.length; j++) {
        list.push(qs[j]);
      }
    }
    var quiz = Array.isArray(data.quiz) ? data.quiz : [];
    for (var k = 0; k < quiz.length; k++) {
      list.push(quiz[k]);
    }
    return list;
  }

  // Построение индекса вопросов по id
  function buildQuestionIndex() {
    var all = getAllQuestions();
    var index = {};
    for (var i = 0; i < all.length; i++) {
      var q = all[i];
      if (q && q.id) {
        index[q.id] = q;
      }
    }
    return index;
  }

  // Получение общей суммы баллов
  function getTotalPoints() {
    var all = getAllQuestions();
    var sum = 0;
    for (var i = 0; i < all.length; i++) {
      sum += Number(all[i].points) || 0;
    }
    return sum;
  }

  // --- Хранилище ---

  // Состояние по умолчанию
  function defaultState() {
    return {
      remainingSec: totalSeconds,
      answers: {},
      checked: {},
      finished: false,
      name: ''
    };
  }

  // Загрузка состояния из localStorage
  function loadState() {
    try {
      var raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return defaultState();
      var parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object') return defaultState();
      // Аккуратно восстанавливаем поля
      var st = defaultState();
      if (typeof parsed.remainingSec === 'number' && isFinite(parsed.remainingSec)) {
        st.remainingSec = Math.max(0, Math.floor(parsed.remainingSec));
      }
      if (parsed.answers && typeof parsed.answers === 'object') {
        st.answers = parsed.answers;
      }
      if (parsed.checked && typeof parsed.checked === 'object') {
        st.checked = parsed.checked;
      }
      if (typeof parsed.finished === 'boolean') {
        st.finished = parsed.finished;
      }
      if (typeof parsed.name === 'string') {
        st.name = parsed.name;
      }
      return st;
    } catch (e) {
      // При ошибке чтения начинаем с чистого состояния
      return defaultState();
    }
  }

  // Сохранение состояния в localStorage
  function saveState() {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) {
      // localStorage может быть недоступен — молча игнорируем
    }
  }

  // --- Таймер ---

  // Обновление отображения таймера
  function renderTimer() {
    var el = byId('timer');
    if (el) {
      el.textContent = formatTime(state.remainingSec);
    }
    // Предупреждение при 10 минутах и меньше
    if (el) {
      if (state.remainingSec <= 600 && state.remainingSec > 0) {
        el.classList.add('warn');
      } else if (state.remainingSec <= 0) {
        el.classList.add('warn');
      } else {
        el.classList.remove('warn');
      }
    }
  }

  // Остановка таймера
  function stopTimer() {
    if (timerId !== null) {
      clearInterval(timerId);
      timerId = null;
    }
  }

  // Обработка истечения времени
  function handleTimeUp() {
    stopTimer();
    state.remainingSec = 0;
    renderTimer();
    var el = byId('timer');
    if (el) {
      el.textContent = '00:00';
      el.classList.add('warn');
    }
    // Показываем сообщение об окончании времени в блоке таймера/прогресса
    showTimeUpMessage();
    saveState();
  }

  // Сообщение о завершении времени (только textContent, без вставки HTML)
  function showTimeUpMessage() {
    var msg = byId('time-up-message');
    if (!msg) {
      // Если отдельного блока нет, добавим текст рядом с таймером
      var timerEl = byId('timer');
      if (timerEl && timerEl.parentNode) {
        msg = document.createElement('div');
        msg.id = 'time-up-message';
        msg.className = 'time-up-message';
        timerEl.parentNode.appendChild(msg);
      }
    }
    if (msg) {
      msg.textContent = 'Время вышло. Вы можете завершить работу и посмотреть результат.';
    }
  }

  // Один тик таймера
  function tickTimer() {
    if (state.finished) {
      stopTimer();
      return;
    }
    if (state.remainingSec <= 0) {
      handleTimeUp();
      return;
    }
    state.remainingSec -= 1;
    if (state.remainingSec <= 0) {
      state.remainingSec = 0;
      renderTimer();
      handleTimeUp();
      return;
    }
    renderTimer();
    // Периодически сохраняем время (каждую секунду — надёжно и просто)
    saveState();
  }

  // Запуск таймера
  function startTimer() {
    stopTimer();
    renderTimer();
    if (state.remainingSec <= 0) {
      handleTimeUp();
      return;
    }
    if (state.finished) {
      return;
    }
    timerId = setInterval(tickTimer, 1000);
  }

  // --- Ответы и проверка ---

  // Получить текущее значение ответа из DOM для вопроса
  function getAnswerFromDom(qid, qDef) {
    var type = (qDef && qDef.type) || '';
    if (type === 'choice') {
      var radios = document.querySelectorAll('input[type="radio"][name="' + cssEscape(qid) + '"]');
      for (var i = 0; i < radios.length; i++) {
        if (radios[i].checked) {
          return String(radios[i].value || '');
        }
      }
      return '';
    }
    // short (textarea.q-input) — ищем внутри .q[data-qid]
    var container = document.querySelector('.q[data-qid="' + cssEscape(qid) + '"]');
    if (container) {
      var ta = container.querySelector('textarea.q-input');
      if (ta) return String(ta.value || '');
      // На всякий случай поддержим input
      var inp = container.querySelector('input.q-input');
      if (inp) return String(inp.value || '');
    }
    return '';
  }

  // Экранирование значения для CSS-селектора по атрибуту
  function cssEscape(value) {
    // Простой безопасный escape для кавычек и обратных слэшей
    return String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"');
  }

  // Установить значение ответа в DOM (при восстановлении)
  function setAnswerToDom(qid, qDef, value) {
    if (value === undefined || value === null) return;
    var type = (qDef && qDef.type) || '';
    if (type === 'choice') {
      var radios = document.querySelectorAll('input[type="radio"][name="' + cssEscape(qid) + '"]');
      for (var i = 0; i < radios.length; i++) {
        if (String(radios[i].value) === String(value)) {
          radios[i].checked = true;
        }
      }
      return;
    }
    var container = document.querySelector('.q[data-qid="' + cssEscape(qid) + '"]');
    if (container) {
      var ta = container.querySelector('textarea.q-input');
      if (ta) {
        ta.value = String(value);
        return;
      }
      var inp = container.querySelector('input.q-input');
      if (inp) {
        inp.value = String(value);
      }
    }
  }

  // Считать ответ из DOM и сохранить в state
  function captureAnswer(qid) {
    var qDef = questionIndex[qid];
    var val = getAnswerFromDom(qid, qDef);
    state.answers[qid] = val;
    saveState();
  }

  // Проверка ответа на вопрос
  function checkAnswer(qid) {
    var qDef = questionIndex[qid];
    if (!qDef) return;

    // Берём актуальный ответ из DOM
    var userValue = getAnswerFromDom(qid, qDef);
    state.answers[qid] = userValue;

    var type = qDef.type || 'short';
    var ok = false;

    if (type === 'choice') {
      // Для choice сравниваем букву ответа
      var correct = String(qDef.answer || '').trim().toUpperCase().charAt(0);
      var given = String(userValue || '').trim().toUpperCase().charAt(0);
      ok = correct !== '' && given === correct;
    } else {
      // Для short — совпадение по ключевым словам
      var userNorm = normalizeText(userValue);
      var keys = Array.isArray(qDef.answer_key) ? qDef.answer_key : [];
      var minMatches = Number(qDef.min_matches);
      if (!isFinite(minMatches) || minMatches <= 0) minMatches = 1;
      var matches = 0;
      for (var i = 0; i < keys.length; i++) {
        var keyNorm = normalizeText(String(keys[i]));
        if (!keyNorm) continue;
        // Ищем ключевое слово/фразу в нормализованном ответе
        if (userNorm.indexOf(keyNorm) !== -1) {
          matches += 1;
        }
      }
      ok = matches >= minMatches;
    }

    var points = Number(qDef.points) || 0;
    var earned = ok ? points : 0;
    state.checked[qid] = { ok: ok, earned: earned };

    // Показываем обратную связь
    renderFeedback(qid, ok, earned, qDef);

    // Обновляем прогресс и счёт
    updateProgress();
    updateScore();
    saveState();
  }

  // Отрисовка блока обратной связи для вопроса
  function renderFeedback(qid, ok, earned, qDef) {
    var fb = document.querySelector('.q-feedback[data-qid="' + cssEscape(qid) + '"]');
    if (!fb) return;

    // Очищаем содержимое безопасно
    while (fb.firstChild) {
      fb.removeChild(fb.firstChild);
    }

    fb.classList.remove('ok', 'bad');
    fb.classList.add(ok ? 'ok' : 'bad');

    var points = Number(qDef.points) || 0;
    var title = document.createElement('div');
    title.className = 'q-feedback-title';
    title.textContent = ok ? ('Верно (+' + earned + ' из ' + points + ')') : ('Неверно (0 из ' + points + ')');
    fb.appendChild(title);

    if (qDef && qDef.explain) {
      var explain = document.createElement('div');
      explain.className = 'q-feedback-explain';
      // Текст объяснения берём из данных (не от пользователя) — но всё равно используем textContent
      explain.textContent = String(qDef.explain);
      fb.appendChild(explain);
    }

    fb.style.display = '';
  }

  // Восстановление отображения обратной связи из состояния
  function restoreFeedback(qid) {
    var info = state.checked[qid];
    var qDef = questionIndex[qid];
    if (!info || !qDef) return;
    renderFeedback(qid, !!info.ok, Number(info.earned) || 0, qDef);
  }

  // --- Прогресс и счёт ---

  // Подсчёт количества отвеченных вопросов (есть непустой ответ или проверено)
  function countAnswered() {
    var all = getAllQuestions();
    var count = 0;
    for (var i = 0; i < all.length; i++) {
      var qid = all[i].id;
      if (!qid) continue;
      var ans = state.answers[qid];
      var hasAnswer = ans !== undefined && ans !== null && String(ans).trim() !== '';
      var wasChecked = !!state.checked[qid];
      if (hasAnswer || wasChecked) count += 1;
    }
    return count;
  }

  // Обновление прогресс-бара
  function updateProgress() {
    var all = getAllQuestions();
    var total = all.length;
    var answered = countAnswered();
    var percent = total > 0 ? Math.round((answered / total) * 100) : 0;

    var fill = byId('progress-fill');
    if (fill) {
      fill.style.width = percent + '%';
    }
    var text = byId('progress-text');
    if (text) {
      text.textContent = 'Отвечено: ' + answered + ' из ' + total + ' (' + percent + '%)';
    }
  }

  // Подсчёт набранных баллов
  function getEarnedPoints() {
    var sum = 0;
    for (var qid in state.checked) {
      if (Object.prototype.hasOwnProperty.call(state.checked, qid)) {
        var item = state.checked[qid];
        if (item && typeof item.earned === 'number') {
          sum += item.earned;
        }
      }
    }
    return sum;
  }

  // Обновление счётчика баллов
  function updateScore() {
    var earned = getEarnedPoints();
    var total = getTotalPoints();
    var el = byId('score-text');
    if (el) {
      el.textContent = 'Баллы: ' + earned + ' из ' + total;
    }
  }

  // --- Завершение и оценка ---

  // Определение оценки по правилам grading из meta
  function getGrade(percent) {
    var data = getExamData();
    var meta = data.meta || {};
    var grading = meta.grading;
    var result = '';

    if (Array.isArray(grading)) {
      // Выбираем правило с максимальным порогом, который пройден
      var best = null;
      for (var i = 0; i < grading.length; i++) {
        var g = grading[i];
        if (!g || typeof g !== 'object') continue;
        var min = Number(g.min);
        if (!isFinite(min)) min = Number(g.min_percent);
        if (!isFinite(min)) min = Number(g.threshold);
        if (!isFinite(min)) continue;
        if (percent >= min) {
          if (!best || min >= best.min) {
            best = {
              min: min,
              label: String(g.label || g.grade || g.title || g.name || '')
            };
          }
        }
      }
      if (best) result = best.label;
    } else if (grading && typeof grading === 'object') {
      // Объект вида { "90": "Отлично", ... } или {excellent: {min:.., label:..}}
      var keys = Object.keys(grading);
      var bestMin = -1;
      for (var k = 0; k < keys.length; k++) {
        var key = keys[k];
        var val = grading[key];
        var minVal = Number(key);
        var labelVal = '';
        if (val && typeof val === 'object') {
          if (isFinite(Number(val.min))) minVal = Number(val.min);
          if (isFinite(Number(val.min_percent))) minVal = Number(val.min_percent);
          labelVal = String(val.label || val.grade || val.title || val.name || '');
        } else {
          labelVal = String(val);
        }
        if (isFinite(minVal) && percent >= minVal && minVal >= bestMin) {
          bestMin = minVal;
          result = labelVal;
        }
      }
    }

    // Запасной вариант, если grading не задан
    if (!result) {
      if (percent >= 90) result = 'Отлично';
      else if (percent >= 75) result = 'Хорошо';
      else if (percent >= 60) result = 'Удовлетворительно';
      else result = 'Нужно повторить материал';
    }
    return result;
  }

  // Завершение экзамена
  function finishExam() {
    // Считываем имя из поля сертификата
    var nameInput = byId('certificate-name');
    if (nameInput) {
      state.name = String(nameInput.value || '').trim();
    }

    state.finished = true;
    stopTimer();

    var earned = getEarnedPoints();
    var total = getTotalPoints();
    var percent = total > 0 ? Math.round((earned / total) * 100) : 0;
    var grade = getGrade(percent);

    // Показываем итог в блоке результата
    showResult(earned, total, percent, grade);

    // Показываем сертификат при >= 90%
    var cert = byId('certificate');
    if (cert) {
      if (percent >= 90) {
        cert.hidden = false;
        cert.classList.remove('hidden');
        cert.style.display = '';
      } else {
        cert.hidden = true;
        cert.classList.add('hidden');
        cert.style.display = 'none';
      }
    }

    saveState();
  }

  // Отображение итогового результата
  function showResult(earned, total, percent, grade) {
    var box = byId('result-summary');
    if (!box) {
      // Если отдельного блока нет, создадим его после кнопки завершения
      var btn = byId('btn-finish');
      if (btn && btn.parentNode) {
        box = document.createElement('div');
        box.id = 'result-summary';
        box.className = 'result-summary';
        btn.parentNode.appendChild(box);
      }
    }
    if (!box) return;

    while (box.firstChild) {
      box.removeChild(box.firstChild);
    }

    var title = document.createElement('div');
    title.className = 'result-title';
    title.textContent = 'Итог';
    box.appendChild(title);

    var line1 = document.createElement('div');
    line1.textContent = 'Набрано баллов: ' + earned + ' из ' + total + ' (' + percent + '%).';
    box.appendChild(line1);

    var line2 = document.createElement('div');
    line2.textContent = 'Оценка: ' + grade;
    box.appendChild(line2);

    var nameInput = byId('certificate-name');
    var name = nameInput ? String(nameInput.value || '').trim() : state.name;
    if (name) {
      var line3 = document.createElement('div');
      line3.textContent = 'Участник: ' + name;
      box.appendChild(line3);
    }

    box.style.display = '';
  }

  // --- Сброс ---

  // Очистка прогресса с подтверждением
  function resetExam() {
    var ok = window.confirm('Сбросить все ответы и таймер? Это действие нельзя отменить.');
    if (!ok) return;

    stopTimer();
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (e) {
      // игнорируем ошибку
    }

    state = defaultState();

    // Очищаем поля ввода
    clearAllInputs();

    // Очищаем обратную связь
    clearAllFeedback();

    // Сбрасываем сертификат и результат
    resetResultUi();

    // Сбрасываем имя
    var nameInput = byId('certificate-name');
    if (nameInput) nameInput.value = '';

    // Обновляем отображение
    renderTimer();
    updateProgress();
    updateScore();
    startTimer();
  }

  // Очистка всех полей ответов
  function clearAllInputs() {
    var textareas = document.querySelectorAll('textarea.q-input');
    for (var i = 0; i < textareas.length; i++) {
      textareas[i].value = '';
    }
    var inputs = document.querySelectorAll('input.q-input');
    for (var j = 0; j < inputs.length; j++) {
      inputs[j].value = '';
    }
    var radios = document.querySelectorAll('input[type="radio"]');
    for (var k = 0; k < radios.length; k++) {
      radios[k].checked = false;
    }
  }

  // Очистка всех блоков обратной связи
  function clearAllFeedback() {
    var blocks = document.querySelectorAll('.q-feedback');
    for (var i = 0; i < blocks.length; i++) {
      while (blocks[i].firstChild) {
        blocks[i].removeChild(blocks[i].firstChild);
      }
      blocks[i].classList.remove('ok', 'bad');
      blocks[i].style.display = 'none';
    }
  }

  // Сброс UI результата и сертификата
  function resetResultUi() {
    var cert = byId('certificate');
    if (cert) {
      cert.hidden = true;
      cert.classList.add('hidden');
      cert.style.display = 'none';
    }
    var box = byId('result-summary');
    if (box) {
      while (box.firstChild) {
        box.removeChild(box.firstChild);
      }
      box.style.display = 'none';
    }
    var msg = byId('time-up-message');
    if (msg) {
      msg.textContent = '';
      msg.style.display = 'none';
    }
  }

  // --- Навигация ---

  // Плавная навигация по якорям .nav-link[href^="#"]
  function setupSmoothNav() {
    var links = document.querySelectorAll('.nav-link[href^="#"]');
    for (var i = 0; i < links.length; i++) {
      links[i].addEventListener('click', function (e) {
        var href = this.getAttribute('href');
        if (!href || href.charAt(0) !== '#') return;
        var targetId = href.slice(1);
        if (!targetId) return;
        var target = document.getElementById(targetId);
        if (!target) return;
        e.preventDefault();
        // Плавная прокрутка
        if (typeof target.scrollIntoView === 'function') {
          try {
            target.scrollIntoView({ behavior: 'smooth', block: 'start' });
          } catch (err) {
            target.scrollIntoView(true);
          }
        }
        // Обновляем hash без резкого прыжка
        if (history && typeof history.pushState === 'function') {
          history.pushState(null, '', '#' + targetId);
        }
      });
    }
  }

  // Подсветка активного раздела в навигации
  function setupActiveSectionHighlight() {
    var links = document.querySelectorAll('.nav-link[href^="#"]');
    if (!links.length) return;

    // Собираем секции, на которые ссылаются навигационные ссылки
    var sections = [];
    for (var i = 0; i < links.length; i++) {
      var href = links[i].getAttribute('href');
      if (!href || href.charAt(0) !== '#') continue;
      var id = href.slice(1);
      var el = document.getElementById(id);
      if (el) {
        sections.push({ id: id, el: el, link: links[i] });
      }
    }
    if (!sections.length) return;

    function updateActive() {
      // Выбираем секцию, ближайшую к верхней части окна
      var currentId = '';
      var offset = 120; // небольшой отступ для фиксированной шапки
      for (var j = 0; j < sections.length; j++) {
        var rect = sections[j].el.getBoundingClientRect();
        if (rect.top <= offset && rect.bottom > offset) {
          currentId = sections[j].id;
          break;
        }
      }
      // Если ничего не попало, берём последнюю секцию выше середины экрана
      if (!currentId) {
        for (var k = sections.length - 1; k >= 0; k--) {
          var r = sections[k].el.getBoundingClientRect();
          if (r.top <= offset) {
            currentId = sections[k].id;
            break;
          }
        }
      }
      // Применяем класс active
      for (var n = 0; n < links.length; n++) {
        links[n].classList.remove('active');
      }
      for (var m = 0; m < sections.length; m++) {
        if (sections[m].id === currentId) {
          sections[m].link.classList.add('active');
        }
      }
    }

    window.addEventListener('scroll', updateActive);
    window.addEventListener('resize', updateActive);
    updateActive();
  }

  // --- Привязка событий ---

  // Привязка обработчиков к кнопкам проверки
  function bindCheckButtons() {
    var buttons = document.querySelectorAll('.check-btn[data-qid]');
    for (var i = 0; i < buttons.length; i++) {
      (function (btn) {
        btn.addEventListener('click', function () {
          var qid = btn.getAttribute('data-qid');
          if (qid) checkAnswer(qid);
        });
      })(buttons[i]);
    }
  }

  // Привязка сохранения ответов при вводе/изменении
  function bindAnswerInputs() {
    // Текстовые поля
    var textareas = document.querySelectorAll('textarea.q-input');
    for (var i = 0; i < textareas.length; i++) {
      (function (ta) {
        ta.addEventListener('input', function () {
          var container = ta.closest('.q[data-qid]');
          if (!container) return;
          var qid = container.getAttribute('data-qid');
          if (qid) captureAnswer(qid);
        });
      })(textareas[i]);
    }
    // Радиокнопки
    var radios = document.querySelectorAll('input[type="radio"]');
    for (var j = 0; j < radios.length; j++) {
      (function (radio) {
        radio.addEventListener('change', function () {
          var name = radio.getAttribute('name');
          if (name) captureAnswer(name);
        });
      })(radios[j]);
    }
  }

  // Привязка кнопок завершения и сброса
  function bindActionButtons() {
    var finishBtn = byId('btn-finish');
    if (finishBtn) {
      finishBtn.addEventListener('click', function () {
        finishExam();
      });
    }
    var resetBtn = byId('btn-reset');
    if (resetBtn) {
      resetBtn.addEventListener('click', function () {
        resetExam();
      });
    }
    // Сохраняем имя при вводе
    var nameInput = byId('certificate-name');
    if (nameInput) {
      nameInput.addEventListener('input', function () {
        state.name = String(nameInput.value || '');
        saveState();
      });
    }
  }

  // --- Восстановление ---

  // Восстановление ответов в DOM из состояния
  function restoreAnswers() {
    for (var qid in state.answers) {
      if (Object.prototype.hasOwnProperty.call(state.answers, qid)) {
        var qDef = questionIndex[qid];
        setAnswerToDom(qid, qDef, state.answers[qid]);
      }
    }
    // Восстанавливаем имя
    var nameInput = byId('certificate-name');
    if (nameInput && state.name) {
      nameInput.value = state.name;
    }
  }

  // Восстановление обратной связи по проверенным вопросам
  function restoreCheckedFeedback() {
    for (var qid in state.checked) {
      if (Object.prototype.hasOwnProperty.call(state.checked, qid)) {
        restoreFeedback(qid);
      }
    }
  }

  // Восстановление результата, если экзамен был завершён
  function restoreFinishState() {
    if (!state.finished) return;
    var earned = getEarnedPoints();
    var total = getTotalPoints();
    var percent = total > 0 ? Math.round((earned / total) * 100) : 0;
    var grade = getGrade(percent);
    showResult(earned, total, percent, grade);

    var cert = byId('certificate');
    if (cert) {
      if (percent >= 90) {
        cert.hidden = false;
        cert.classList.remove('hidden');
        cert.style.display = '';
      } else {
        cert.hidden = true;
        cert.classList.add('hidden');
        cert.style.display = 'none';
      }
    }
  }

  // --- Инициализация ---

  function init() {
    var data = getExamData();
    var meta = data.meta || {};

    // Длительность из meta.duration_min (по умолчанию 90 минут)
    var durationMin = Number(meta.duration_min);
    if (!isFinite(durationMin) || durationMin <= 0) durationMin = 90;
    totalSeconds = Math.round(durationMin * 60);

    // Индекс вопросов
    questionIndex = buildQuestionIndex();

    // Загружаем состояние
    state = loadState();

    // Если сохранённое время больше полной длительности (сменились настройки) — ограничим
    if (state.remainingSec > totalSeconds) {
      state.remainingSec = totalSeconds;
    }
    // Если это совсем первый запуск (нет сохранённых ответов/времени в хранилище) — уже выставлено default
    // Но если remainingSec некорректный, сбросим
    if (!isFinite(state.remainingSec) || state.remainingSec < 0) {
      state.remainingSec = totalSeconds;
    }

    // Восстанавливаем ответы и UI
    restoreAnswers();
    restoreCheckedFeedback();
    updateProgress();
    updateScore();
    restoreFinishState();

    // Привязываем события
    bindCheckButtons();
    bindAnswerInputs();
    bindActionButtons();
    setupSmoothNav();
    setupActiveSectionHighlight();

    // Запускаем таймер
    if (state.finished) {
      renderTimer();
      stopTimer();
    } else {
      startTimer();
    }

    // Сохраняем состояние при уходе со страницы
    window.addEventListener('beforeunload', function () {
      // Обновляем имя перед уходом
      var nameInput = byId('certificate-name');
      if (nameInput) {
        state.name = String(nameInput.value || '');
      }
      saveState();
    });
  }

  // Запуск после готовности DOM
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
