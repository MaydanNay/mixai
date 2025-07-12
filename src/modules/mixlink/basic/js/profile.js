import { makeBackgroundDraggable } from '/mixlink/basic/js/dragUtils.js';

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById('edit-profile-form');
    const desc = document.getElementById('page-description');
    const counter = document.getElementById('char-counter');
    const avatarInput = document.getElementById('avatar-upload');
    const coverInput = document.getElementById('cover-upload');
    const avatarImage = document.querySelector('.avatar');
    const coverElement = document.querySelector('.profile-cover-image');
    const posField = document.getElementById('cover-bg-position');
    const changeCoverBtn = document.getElementById('change-cover-btn');
    const removeAvatarBtn = document.getElementById('remove-avatar-btn');
    const removeCoverBtn = document.getElementById('remove-cover-btn');

    // Как только скрипт загрузился — ставим курсор «рука»
    // coverElement.style.cursor = 'grab';

    // Включаем draggable‑лидер для обложки:
    makeBackgroundDraggable(coverElement, posField);

    // Инициалная видимость кнопок «удалить»
    function updateDeleteButtons() {
        removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.svg") ? "none" : "flex";
        const bg = getComputedStyle(coverElement).backgroundImage;
        removeCoverBtn.style.display = (bg && bg !== 'none') ? 'flex' : 'none';
    }
    updateDeleteButtons();

    // 1) Подхват позиции из скрытого поля
    const initialPos = posField.value.trim();
    if (initialPos) {
        coverElement.style.backgroundPosition = initialPos;
        posField.value = initialPos;

        // 2) Сразу же применяем остальные стили, чтобы всё совпадало:
        coverElement.style.backgroundSize   = 'cover';
        coverElement.style.backgroundRepeat = 'no-repeat';

        // 3) Переподключаем delete‑кнопку, потому что фон теперь есть:
        updateDeleteButtons();
    }

    // 2) Вычислить dataset.* для drag
    const bg = getComputedStyle(coverElement).backgroundImage;
    if (bg && bg !== 'none') {
        const urlMatch = bg.match(/url\(["']?(.*?)["']?\)/);
        if (urlMatch) {
            const imgInit = new Image();
            imgInit.onload = () => {
                const cw = coverElement.clientWidth;
                const ch = coverElement.clientHeight;
                const scale = Math.max(cw / imgInit.width, ch / imgInit.height);
                coverElement.dataset.minX = cw - imgInit.width * scale;
                coverElement.dataset.minY = ch - imgInit.height * scale;
            };
            imgInit.src = urlMatch[1];
        }
    }

    // Предпросмотр аватара
    avatarInput.addEventListener('change', () => {
        const file = avatarInput.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = e => {
                avatarImage.src = e.target.result;
                updateDeleteButtons();
            };
            reader.readAsDataURL(file);
        }
    });

    // Предпросмотр обложки
    changeCoverBtn.addEventListener('click', () => coverInput.click());
    coverInput.addEventListener('change', () => {
        const file = coverInput.files[0];
        if (!file) return;

        // Блокируем кнопку и показываем спиннер на обложке
        LoadingOverlay.show(coverElement);

        // Читаем файл
        const reader = new FileReader();
        reader.onload = e => {
            // 1) Устанавливаем превью временно, чтобы определить размер контейнера
            coverElement.style.backgroundImage = `url(${e.target.result})`;
            coverElement.style.backgroundSize = 'cover';
            coverElement.style.backgroundRepeat = 'no-repeat';
            coverElement.style.backgroundPosition = '0px 0px';

            // 2) Подгружаем Image для получения натуральных размеров
            const img = new Image();
            img.onload = () => {
                // 3) Вычисляем minX / minY для drag
                const cw = coverElement.clientWidth;
                const ch = coverElement.clientHeight;
                const scale = Math.max(cw / img.width, ch / img.height);

                coverElement.dataset.naturalWidth = img.width;
                coverElement.dataset.naturalHeight = img.height;
                coverElement.dataset.minX = cw - img.width * scale;
                coverElement.dataset.minY = ch - img.height * scale;

                // 4) Убираем спиннер и показываем кнопку «Удалить»
                LoadingOverlay.hide(coverElement);
                removeCoverBtn.style.display = 'flex';
            };
            img.src = e.target.result;
        };
        reader.readAsDataURL(file);
    });

    // // Drag’n’drop для обложки
    // if (!coverElement.style.backgroundPosition) {
    //     coverElement.style.backgroundPosition = '0px 0px';
    // }
    // coverElement.style.touchAction = 'none';
    // coverElement.style.userSelect = 'none';

    // let isDraggingCover = false, startX = 0, startY = 0, initX = 0, initY = 0;

    // // Обработка начала перетаскивания
    // function onCoverPointerDown(e) {
    //     coverElement.style.cursor = 'grabbing';
    //     const bg = getComputedStyle(coverElement).backgroundImage;
    //     if (!bg || bg === 'none') return;

    //     isDraggingCover = true;
    //     startX = e.clientX;
    //     startY = e.clientY;

    //     // const pos = getComputedStyle(coverElement).backgroundPosition || '0px 0px';
        
    //     // // ← Читаем начальное смещение из inline-style, а не только из computed
    //     // const inlinePos = coverElement.style.backgroundPosition;
    //     // const posStr = inlinePos && inlinePos !== 'initial' ? inlinePos : getComputedStyle(coverElement).backgroundPosition;

    //     // const match = posStr.match(/(-?\d+)px\s+(-?\d+)px/);
    //     // if (match) {
    //     //     [initXc, initYc] = match.slice(1).map(Number);
    //     // } else {
    //     //     initXc = 0;
    //     //     initYc = 0;
    //     // }

    //     // Разбираем inline‑стиль "Xpx Ypx"
    //     const [sx, sy] = coverElement.style.backgroundPosition.split(' ').map(v => parseInt(v, 10));
    //     initX = isNaN(sx) ? 0 : sx;
    //     initY = isNaN(sy) ? 0 : sy;

    //     // захватываем указатель, чтобы pointermove/up всегда шли к нам
    //     coverElement.setPointerCapture(e.pointerId);
    //     e.preventDefault();
    // };

    // // Обработка движения
    // function onCoverPointerMove(e) {
    //     coverElement.style.cursor = 'grab';
    //     if (!isDraggingCover) return;

    //     let x = initX + (e.clientX - startX);
    //     let y = initY + (e.clientY - startY);

    //     const minX = +coverElement.dataset.minX || 0;
    //     const minY = +coverElement.dataset.minY || 0;

    //     // Ограничиваем смещение
    //     x = Math.max(minX, Math.min(0, x));
    //     y = Math.max(minY, Math.min(0, y));

    //     // Записываем прямо в inline-style
    //     coverElement.style.backgroundPosition = `${x}px ${y}px`;
    //     e.preventDefault();
    // };

    // // Окончание перетаскивания
    // function onCoverPointerUp(e) {
    //     if (isDraggingCover) {
    //         coverElement.releasePointerCapture(e.pointerId);
    //         posField.value = coverElement.style.backgroundPosition;
    //     }
    //     isDraggingCover = false;
    //     coverElement.style.cursor = 'grab';
    //     e.preventDefault();
    // };

    // // Регистрация слушателей
    // coverElement.addEventListener('pointerdown', onCoverPointerDown);
    // coverElement.addEventListener('pointermove', onCoverPointerMove);
    // coverElement.addEventListener('pointerup', onCoverPointerUp);
    // coverElement.addEventListener('pointercancel', onImgPointerUp);
    // coverElement.addEventListener('pointerleave',  e => { if (!isDragging) imagePlaceholder.style.cursor = 'grab'; });

    // Удаление аватара
    removeAvatarBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('/mixlink/delete/avatar', { method: 'POST' });
            if (response.ok) {
                avatarImage.src = "/common/images/default-avatar.svg";
                avatarInput.value = "";
                updateDeleteButtons();
            } else {
                showNotification('Ошибка при удалении аватара');
            }
        } catch (error) {
            console.error('Ошибка при удалении аватара:', error);
            showNotification('Не удалось удалить аватар');
        }
    });

    // Удаление обложки (POST /mixlink/delete/cover)
    removeCoverBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('/mixlink/delete/cover', { method: 'POST' });
            if (response.ok) {
                coverElement.style.backgroundImage = "";
                coverInput.value = "";
                updateDeleteButtons();
            } else {
                showNotification('Ошибка при удалении обложки');
            }
        } catch (error) {
            console.error('Ошибка при удалении обложки:', error);
            showNotification('Не удалось удалить обложку');
        }
    });

    // Счётчик символов для описания
    counter.textContent = `${desc.value.length}/300`;
    desc.addEventListener('input', () => {
        const len = desc.value.length;
        counter.textContent = `${len}/300`;
        counter.style.color = len > 300 ? 'red' : '';
    });

    // Сабмит формы через Fetch
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const formData = new FormData(form);
        try {
            const response = await fetch('/mixlink/save', {
                method: 'POST',
                body: formData
            });
            if (!response.ok) {
                const error = await response.json();
                showNotification('Ошибка: ' + (error.detail || 'Не удалось сохранить'));
                return;
            }
            const result = await response.json();
            window.location.href = result.url;
        } catch (err) {
            console.error(err);
            showNotification('Произошла ошибка при запросе');
        }
    });

    if (desc && counter) {
        // Счетчик символов для описания
        counter.textContent = `${desc.value.length}/300`;
        desc.addEventListener('input', () => {
            const len = desc.value.length;
            counter.textContent = `${len}/300`;
            counter.style.color = len > 300 ? 'red' : '';
        });

        // Функция для автоматической подстройки высоты
        function autoResizeTextarea(textarea) {
            textarea.style.height = 'auto'; // Сбрасываем высоту
            textarea.style.height = `${textarea.scrollHeight}px`; // Устанавливаем высоту по содержимому
        }

        // Привязываем обработчик к textarea
        desc.addEventListener('input', function () {
            autoResizeTextarea(this);
        });

        // Устанавливаем высоту при загрузке
        autoResizeTextarea(desc);
    }
});