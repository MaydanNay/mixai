document.addEventListener("DOMContentLoaded", function () {
    const avatarImage = document.querySelector('.avatar');
    const coverElement = document.querySelector('.profile-cover-image');
    const removeAvatarBtn = document.getElementById('remove-avatar-btn');
    const removeCoverBtn = document.getElementById('remove-cover-btn');
    const avatarInput = document.getElementById('avatar-upload');
    const coverInput = document.getElementById('cover-upload');
    const changeCoverButton = document.getElementById('change-cover-btn');
    const form = document.getElementById('edit-profile-form');

    // Функция для обновления видимости кнопок удаления
    function updateDeleteButtons() {
        removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.svg") ? "none" : "flex";
        const bg = window.getComputedStyle(coverElement).backgroundImage;
        const hasCover = bg !== 'none' && !bg.match(/^url\(["']?["']?\)$/);
        removeCoverBtn.style.display = hasCover ? 'flex' : 'none';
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
    changeCoverButton.addEventListener('click', () => coverInput.click());
    coverInput.addEventListener('change', () => {
        const file = coverInput.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = e => {
                coverElement.style.backgroundImage = `url(${e.target.result})`;
                coverElement.style.backgroundSize = '100%';
                coverElement.style.backgroundPosition = '50% 50%';
                updateDeleteButtons();
            };
            reader.readAsDataURL(file);
        }
    });
    
    // Отправка формы
    form.addEventListener('submit', async event => {
        event.preventDefault();

        const formData = new FormData(form);
        // if (avatarInput.files[0]) formData.append('avatar_image', avatarInput.files[0]);
        // if (coverInput.files[0]) formData.append('cover_image', coverInput.files[0]);

        try {
            const response = await fetch('/business/profile/update', {
                method: 'POST',
                body: formData,
            });
            if (response.ok) {
                window.location.href = '/business/profile';
            } else {
                const errorData = await response.json();
                showNotification('Ошибка при сохранении: ' + errorData.detail);
            }
        } catch (error) {
            showNotification('Произошла ошибка при отправке данных');
        }
    });

    // Удаление аватара
    removeAvatarBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('/business-delete-avatar', { 
                method: 'POST' 
            });
            if (response.ok) {
                avatarImage.src = "/common/images/default-avatar.svg";
                avatarInput.value = "";
                updateDeleteButtons();
            } else {
                showNotification('Ошибка при удалении аватара');
            }
        } catch (error) {
            showNotification('Не удалось удалить аватар');
        }
    });

    // Удаление обложки
    removeCoverBtn.addEventListener('click', async () => {
        try {
            const response = await fetch('/business-delete-cover', { 
                method: 'POST' 
            });
            if (response.ok) {
                coverElement.style.backgroundImage = "";
                coverInput.value = "";
                updateDeleteButtons();
            } else {
                showNotification('Ошибка при удалении обложки');
            }
        } catch (error) {
            showNotification('Не удалось удалить обложку');
        }
    });
});
