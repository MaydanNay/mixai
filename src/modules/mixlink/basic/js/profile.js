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
    const avatarContainer = document.querySelector('.avatar-container');
    const saveButton = document.getElementById('save-button');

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
            LoadingOverlay.show(document.body);

            const reader = new FileReader();
            reader.onload = e => {
                avatarImage.src = e.target.result;
                updateDeleteButtons();
                LoadingOverlay.hide(document.body);
            };
            reader.onerror = () => {
                LoadingOverlay.hide(document.body);
                showNotification('Ошибка чтения файла аватара');
            };
            reader.readAsDataURL(file);
        }
    });

    // Предпросмотр обложки
    changeCoverBtn.addEventListener('click', () => coverInput.click());
    coverInput.addEventListener('change', () => {
        const file = coverInput.files[0];
        if (!file) return;

        LoadingOverlay.show(document.body);

        // Читаем файл
        const reader = new FileReader();
        reader.onload = e => {
            // Устанавливаем превью временно, чтобы определить размер контейнера
            coverElement.style.backgroundImage = `url(${e.target.result})`;
            coverElement.style.backgroundSize = 'cover';
            coverElement.style.backgroundRepeat = 'no-repeat';
            coverElement.style.backgroundPosition = '0px 0px';

            // Подгружаем Image для получения натуральных размеров
            const img = new Image();
            img.onload = () => {
                const cw = coverElement.clientWidth;
                const ch = coverElement.clientHeight;
                const scale = Math.max(cw / img.width, ch / img.height);

                coverElement.dataset.naturalWidth = img.width;
                coverElement.dataset.naturalHeight = img.height;
                coverElement.dataset.minX = cw - img.width * scale;
                coverElement.dataset.minY = ch - img.height * scale;

                // Убираем спиннер и показываем кнопку «Удалить»
                LoadingOverlay.hide(document.body);
                removeCoverBtn.style.display = 'flex';
            };
            img.onerror = () => {
                LoadingOverlay.hide(document.body);
                showNotification('Ошибка загрузки обложки');
            };
            img.src = e.target.result;
        };
        reader.onerror = () => {
            LoadingOverlay.hide(document.body);
            showNotification('Ошибка чтения файла обложки');
        };
        reader.readAsDataURL(file);
    });

    // Удаление аватара
    removeAvatarBtn.addEventListener('click', async () => {
        try {
            LoadingOverlay.show(document.body);

            const response = await fetch('/mixlink/delete/avatar', { method: 'POST' });
            if (response.ok) {
                avatarImage.src = "/common/images/default-avatar.svg";
                avatarInput.value = "";
                updateDeleteButtons();
                LoadingOverlay.hide(document.body);
            } else {
                LoadingOverlay.hide(document.body);
                showNotification('Ошибка при удалении аватара');
            }
        } catch (error) {
            console.error('Ошибка при удалении аватара:', error);
            LoadingOverlay.hide(document.body);
            showNotification('Не удалось удалить аватар');
        }
    });

    // Удаление обложки
    removeCoverBtn.addEventListener('click', async () => {
        try {
            LoadingOverlay.show(document.body);

            const response = await fetch('/mixlink/delete/cover', { method: 'POST' });
            if (response.ok) {
                coverElement.style.backgroundImage = "";
                coverInput.value = "";
                updateDeleteButtons();
                LoadingOverlay.hide(document.body);
            } else {
                LoadingOverlay.hide(document.body);
                showNotification('Ошибка при удалении обложки');
            }
        } catch (error) {
            console.error('Ошибка при удалении обложки:', error);
            LoadingOverlay.hide(document.body);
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

        LoadingOverlay.show(document.body);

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
        } finally {
            LoadingOverlay.hide(document.body);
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
            textarea.style.height = 'auto';
            textarea.style.height = `${textarea.scrollHeight}px`;
        }

        // Привязываем обработчик к textarea
        desc.addEventListener('input', function () {
            autoResizeTextarea(this);
        });

        // Устанавливаем высоту при загрузке
        autoResizeTextarea(desc);
    }
});