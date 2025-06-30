document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById('edit-profile-form');
    const desc = document.getElementById('page-description');
    const counter = document.getElementById('char-counter');
    const avatarInput = document.getElementById('avatar-upload');
    const coverInput = document.getElementById('cover-upload');
    const avatarImage = document.querySelector('.avatar');
    const coverElement = document.querySelector('.profile-cover-image');
    const changeCoverBtn = document.getElementById('change-cover-btn');
    const removeAvatarBtn = document.getElementById('remove-avatar-btn');
    const removeCoverBtn = document.getElementById('remove-cover-btn');

    // Инициалная видимость кнопок «удалить»
    function updateDeleteButtons() {
        removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.svg") 
        ? "none" : "flex";
        removeCoverBtn.style.display = coverElement.style.backgroundImage && coverElement.style.backgroundImage !== "none"
        ? "flex" : "none";
    }
    updateDeleteButtons();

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
        if (file) {
            const reader = new FileReader();
            reader.onload = e => {
                coverElement.style.backgroundImage = `url(${e.target.result})`;
                coverElement.style.backgroundSize = 'cover';
                coverElement.style.backgroundPosition = 'center';
                updateDeleteButtons();
            };
            reader.readAsDataURL(file);
        }
    });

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

        // // 1. Получаем текущее значение поля
        // const pageInput = document.getElementById('page-mxr');
        // const prefix = 'https://mxr.kz/';
        // let mxrValue = pageInput.value.trim();

        // // 2. Если значение начинается с префикса — убираем его
        // if (mxrValue.startsWith(prefix)) {
        //     mxrValue = mxrValue.slice(prefix.length);
        // }

        // 3. Собираем FormData и **перезаписываем** ключ 'mxr'
        const formData = new FormData(form);
        // formData.set('mxr', mxrValue);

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
});

document.addEventListener("DOMContentLoaded", () => {
    const desc = document.getElementById('page-description');
    const counter = document.getElementById('char-counter');

    if (desc && counter) { // Проверяем, что элементы существуют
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