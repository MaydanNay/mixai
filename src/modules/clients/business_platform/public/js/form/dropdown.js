// /business/js/dropdown.js
(function () {
  'use strict';

  // ---- helper ----
  function findContainers(root = document) {
    return Array.from(root.querySelectorAll('[class*="input-dropdown"]'));
  }

  function cleanLabel(fullText) {
    return fullText.replace(/\s*\(.*\)\s*/g, '').trim();
  }

  function getBtnTextElement(btn) {
    return btn.querySelector('.btn-text')
      || btn.querySelector('.btn-text-type')
      || btn.querySelector('.btn-text-style')
      || btn.querySelector('span');
  }

  // Находит опциональное скрытое поле для machine-value:
  // поиск по: data-machine-target, name$="_machine", id$="_machine"
  function findMachineTarget(container) {
    return container.querySelector('input[type="hidden"][data-machine-target]') ||
           container.querySelector('input[type="hidden"][name$="_machine"]') ||
           container.querySelector('input[type="hidden"][id$="_machine"]') ||
           null;
  }

  // ---- инициализация одного контейнера ----
  function initDropdown(container) {
    if (!container || container.dataset.dropdownInit === '1') return;

    const btn = container.querySelector('.dropdown-btn');
    const list = container.querySelector('.dropdown-list');
    const hidden = container.querySelector('input[type="hidden"]'); // основное скрытое поле (отправляется на сервер)
    if (!btn || !list || !hidden) {
      container.dataset.dropdownInit = '1';
      return;
    }

    const btnText = getBtnTextElement(btn);
    const machineTarget = findMachineTarget(container);

    // ---- Инициализация: поддерживаем три варианта начального состояния ----
    // 1) Есть machineTarget.value (сервер/JS уже положил machine) -> используем его, покажем label
    // 2) hidden.value совпадает с data-value (значит в hidden хранится machine) -> скопируем в machineTarget и положим clean в hidden
    // 3) hidden.value — читабельная метка -> показываем её
    (function tryInit() {
      const listItems = Array.from(list.querySelectorAll('li'));
      // case 1
      if (machineTarget && machineTarget.value && machineTarget.value.trim() !== '') {
        const machine = machineTarget.value.trim();
        const found = list.querySelector(`li[data-value="${machine}"]`);
        if (found) {
          btnText && (btnText.textContent = found.textContent.trim());
          // сохраняем в hidden чистую метку, если нужно отправлять человекочитаемое значение
          hidden.value = cleanLabel(found.textContent.trim());
          btn.classList.add('selected');
          return;
        }
      }
      // case 2
      if (hidden.value && hidden.value.trim() !== '') {
        const hv = hidden.value.trim();
        const foundByMachine = list.querySelector(`li[data-value="${hv}"]`);
        if (foundByMachine) {
          // hidden содержит machine — переместим machine в machineTarget (если есть) и положим clean в hidden
          if (machineTarget) machineTarget.value = hv;
          hidden.value = cleanLabel(foundByMachine.textContent.trim());
          btnText && (btnText.textContent = foundByMachine.textContent.trim());
          btn.classList.add('selected');
          return;
        }
        // case 3: hidden уже человекочитаемый label
        btnText && (btnText.textContent = hv);
        btn.classList.add('selected');
        return;
      }
      // иначе оставляем плейсхолдер в кнопке (как в верстке)
    })();

    // --- открывать/закрывать текущий контейнер ---
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      // закрываем все остальные
      findContainers().forEach(c => { if (c !== container) c.classList.remove('open'); });
      container.classList.toggle('open');
      btn.classList.toggle('open');
    });

    // --- выбор элемента ---
    list.addEventListener('click', function (e) {
      const li = e.target.closest('li');
      if (!li) return;
      const machine = li.dataset.value || '';
      const fullText = li.textContent.trim();
      const clean = cleanLabel(fullText);

      // по умолчанию: в основное скрытое поле кладём читабельную метку (чтобы форма отправляла её)
      hidden.value = clean;

      // если есть отдельное поле для machine -> кладём туда машинное значение (оно отправится на сервер)
      if (machineTarget) machineTarget.value = machine;

      // обновляем кнопку
      if (btnText) btnText.textContent = fullText;
      btn.classList.add('selected');

      container.classList.remove('open');
      btn.classList.remove('open');
    });

    // отмечаем инициализированным
    container.dataset.dropdownInit = '1';
  }

  function initAll(root = document) {
    const containers = findContainers(root);
    containers.forEach(initDropdown);
  }

  // --- глобальные слушатели: клик вне и ESC (инициализируем один раз) ---
  document.addEventListener('click', function (e) {
    findContainers().forEach(c => {
      if (!c.contains(e.target)) {
        c.classList.remove('open');
        const b = c.querySelector('.dropdown-btn');
        if (b) b.classList.remove('open');
      }
    });
  });

  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') {
      findContainers().forEach(c => c.classList.remove('open'));
    }
  });

  // автоинициализация
  document.addEventListener('DOMContentLoaded', function () {
    initAll();
  });

  // публичный API
  window.MixDropdown = {
    initAll,
    initDropdown
  };
})();