document.addEventListener("DOMContentLoaded", function () {
    const form = document.getElementById('edit-profile-form');
    const avatarInput = document.getElementById('avatar-upload');
    const coverInput = document.getElementById('cover-upload');
    const avatarImage = document.querySelector('.avatar');
    const coverElement = document.querySelector('.profile-cover-image');
    const changeCoverButton = document.getElementById('change-cover-btn');
    const removeAvatarBtn = document.getElementById('remove-avatar-btn');
    const removeCoverBtn = document.getElementById('remove-cover-btn');

    // Функция для обновления видимости кнопок удаления
    function updateDeleteButtons() {
        removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.svg") ? "none" : "flex";
        removeCoverBtn.style.display = coverElement.style.backgroundImage && coverElement.style.backgroundImage !== "none" ? "flex" : "none";
    }
    updateDeleteButtons();

    // Предпросмотр аватара
    avatarInput.addEventListener('change', function () {
        const file = this.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function (e) {
                avatarImage.src = e.target.result;
                updateDeleteButtons();
            };
            reader.readAsDataURL(file);
        }
    });

    // Предпросмотр обложки
    changeCoverButton.addEventListener('click', () => coverInput.click());
    coverInput.addEventListener('change', function () {
        const file = this.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = function (e) {
                coverElement.style.backgroundImage = `url(${e.target.result})`;
                coverElement.style.backgroundSize = '100%';
                coverElement.style.backgroundPosition = '50% 50%';
                updateDeleteButtons();
            };
            reader.readAsDataURL(file);
        }
    });

    // Удаление аватара
    removeAvatarBtn.addEventListener('click', async function () {
        try {
            const response = await fetch('/business-delete-avatar', { method: 'POST' });
            if (response.ok) {
                avatarImage.src = "/common/images/default-avatar.svg";
                avatarInput.value = "";
                updateDeleteButtons();
            } else {
                alert('Ошибка при удалении аватара');
            }
        } catch (error) {
            console.error('Ошибка при удалении аватара:', error);
            alert('Не удалось удалить аватар');
        }
    });

    // Удаление обложки
    removeCoverBtn.addEventListener('click', async function () {
        try {
            const response = await fetch('/business-delete-cover', { method: 'POST' });
            if (response.ok) {
                coverElement.style.backgroundImage = "";
                coverInput.value = "";
                updateDeleteButtons();
            } else {
                alert('Ошибка при удалении обложки');
            }
        } catch (error) {
            console.error('Ошибка при удалении обложки:', error);
            alert('Не удалось удалить обложку');
        }
    });

    // Отправка формы
    form.addEventListener('submit', async function (event) {
        event.preventDefault();
        const formData = new FormData();
        formData.append('username', document.getElementById('username').value);
        formData.append('mxr', document.getElementById('mxr').value);
        formData.append('fullname', document.getElementById('fullname').value);
        formData.append('phone', document.getElementById('phone').value);
        formData.append('email', document.getElementById('email').value);
        formData.append('city', document.getElementById('city').value);

        if (avatarInput.files[0]) formData.append('avatar_image', avatarInput.files[0]);
        if (coverInput.files[0]) formData.append('cover_image', coverInput.files[0]);

        try {
            const response = await fetch('/update-business-profile', {
                method: 'POST',
                body: formData,
            });
            if (response.ok) {
                window.location.href = '/business-profile';
            } else {
                const errorData = await response.json();
                console.error('Ошибка при сохранении профиля:', errorData.detail);
                alert('Ошибка при сохранении: ' + errorData.detail);
            }
        } catch (error) {
            console.error('Ошибка:', error);
            alert('Произошла ошибка при отправке данных');
        }
    });
});