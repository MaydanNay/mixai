document.addEventListener("DOMContentLoaded", function () {
    const avatarImage = document.querySelector('.avatar');
    const avatarWrapper = document.querySelector('.avatar-wrapper');
    const coverElement = document.querySelector('.profile-cover-image');
    const removeAvatarBtn = document.getElementById('remove-avatar-btn');
    const removeCoverBtn = document.getElementById('remove-cover-btn');
    const avatarInput = document.getElementById('avatar-upload');
    const coverInput = document.getElementById('cover-upload');
    const changeCoverButton = document.getElementById('change-cover-btn');
    const form = document.getElementById('edit-profile-form');

    if (!form) return;
    if (!avatarImage || !avatarInput) {
        console.warn('saveData.js: avatar elements not found', { avatarImage, avatarInput });
    }

    function updateDeleteButtons() {
        try {
            if (removeAvatarBtn && avatarImage) {
                const isDefault = avatarImage.src && avatarImage.src.includes("default-avatar.svg");
                removeAvatarBtn.style.display = isDefault ? "none" : "flex";
            }
            if (removeCoverBtn && coverElement) {
                const bg = window.getComputedStyle(coverElement).backgroundImage;
                const hasCover = bg !== 'none' && !bg.match(/^url\(["']?["']?\)$/);
                removeCoverBtn.style.display = hasCover ? 'flex' : 'none';
            }
        } catch (e) {
            console.error('updateDeleteButtons error', e);
        }
    }
    updateDeleteButtons();

    // Если label/стили мешают — явно откроем файл по клику на картинку/обёртку
    if (avatarWrapper && avatarInput) {
        avatarWrapper.addEventListener('click', (e) => {
            e.preventDefault();
            try {
                avatarInput.click();
            } catch (err) {
                console.error('Не удалось открыть диалог загрузки аватара', err);
            }
        });
    } else if (avatarImage && avatarInput) {
        avatarImage.addEventListener('click', () => {
            try { avatarInput.click(); } catch (e) { console.error(e); }
        });
    }

    // Предпросмотр аватара
    if (avatarInput) {
        avatarInput.addEventListener('change', () => {
            const file = avatarInput.files && avatarInput.files[0];
            if (file && avatarImage) {
                const reader = new FileReader();
                reader.onload = e => {
                    avatarImage.src = e.target.result;
                    updateDeleteButtons();
                };
                reader.readAsDataURL(file);
            }
        });
    }

    // Остальной код — почти без изменений, с защитой от ошибочных null
    if (changeCoverButton && coverInput) {
        changeCoverButton.addEventListener('click', () => coverInput.click());
    }
    if (coverInput) {
        coverInput.addEventListener('change', () => {
            const file = coverInput.files && coverInput.files[0];
            if (file && coverElement) {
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
    }

    form.addEventListener('submit', async event => {
        event.preventDefault();
        const formData = new FormData(form);
        if (avatarInput && avatarInput.files[0]) formData.append('avatar_image', avatarInput.files[0]);
        if (coverInput && coverInput.files[0]) formData.append('cover_image', coverInput.files[0]);

        try {
            const response = await fetch('/profile/update', {
                method: 'POST',
                body: formData,
            });
            if (response.ok) {
                window.location.href = '/profile';
            } else {
                let errText = 'Ошибка';
                try { 
                    const errorData = await response.json(); 
                    errText = errorData.detail || JSON.stringify(errorData); 
                } catch(e) {}
                showNotification('Ошибка при сохранении: ' + errText);
            }
        } catch (error) {
            showNotification('Произошла ошибка при отправке данных');
            console.error(error);
        }
    });

    if (removeAvatarBtn) {
        removeAvatarBtn.addEventListener('click', async () => {
            try {
                const response = await fetch('/delete-avatar', { method: 'POST' });
                if (response.ok) {
                    if (avatarImage) avatarImage.src = "/common/images/default-avatar.svg";
                    if (avatarInput) avatarInput.value = "";
                    updateDeleteButtons();
                } else {
                    showNotification('Ошибка при удалении аватара');
                }
            } catch (error) {
                showNotification('Не удалось удалить аватар');
            }
        });
    }

    if (removeCoverBtn) {
        removeCoverBtn.addEventListener('click', async () => {
            try {
                const response = await fetch('/delete-cover', { method: 'POST' });
                if (response.ok) {
                    if (coverElement) coverElement.style.backgroundImage = "";
                    if (coverInput) coverInput.value = "";
                    updateDeleteButtons();
                } else {
                    showNotification('Ошибка при удалении обложки');
                }
            } catch (error) {
                showNotification('Не удалось удалить обложку');
            }
        });
    }
});
