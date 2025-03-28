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
        removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.png") ? "none" : "flex";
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
            const response = await fetch('/manager-delete-avatar', { method: 'POST' });
            if (response.ok) {
                avatarImage.src = "/common/images/default-avatar.png";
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
            const response = await fetch('/manager-delete-cover', { method: 'POST' });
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
        formData.append('nickname', document.getElementById('nickname').value);
        formData.append('full_name', document.getElementById('full-name').value);
        formData.append('phone_number', document.getElementById('phone-number').value);
        formData.append('email', document.getElementById('email').value);
        formData.append('city', document.getElementById('city').value);
        formData.append('birthdate', document.getElementById('birthdate').value);
        if (avatarInput.files[0]) formData.append('avatar_image', avatarInput.files[0]);
        if (coverInput.files[0]) formData.append('cover_image', coverInput.files[0]);

        try {
            const response = await fetch('/update-manager-profile', {
                method: 'POST',
                body: formData,
            });
            if (response.ok) {
                window.location.href = '/manager-profile';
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