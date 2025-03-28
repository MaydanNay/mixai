function updateDeleteButtons() {
    const avatarImage = document.querySelector('.avatar');
    const coverElement = document.querySelector('.profile-cover-image');
    const removeAvatarBtn = document.getElementById('remove-avatar-btn');
    const removeCoverBtn = document.getElementById('remove-cover-btn');

    removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.png") ? "none" : "flex";
    removeCoverBtn.style.display = (coverElement.style.backgroundImage && coverElement.style.backgroundImage !== "none") ? "flex" : "none";
}

document.addEventListener("DOMContentLoaded", async function () {
    try {
        const response = await fetch('/manager-profile-data');
        if (!response.ok) {
            throw new Error('Не удалось загрузить данные профиля');
        }
        const profile = await response.json();

        // Заполнение полей формы
        document.getElementById("nickname").value = profile.nickname || "";
        document.getElementById("full-name").value = profile.full_name || "";
        document.getElementById("phone-number").value = profile.phone_number || "";
        document.getElementById("email").value = profile.email || "";
        document.getElementById("city").value = profile.city || "";
        document.getElementById("birthdate").value = profile.birthdate || "";

        // Установка изображений
        const avatarImage = document.querySelector('.avatar');
        const coverElement = document.querySelector('.profile-cover-image');
        if (profile.avatar_image_path) {
            avatarImage.src = profile.avatar_image_path;
        } else {
            avatarImage.src = "/common/images/default-avatar.png";
        }
        if (profile.cover_image_path) {
            coverElement.style.backgroundImage = `url(${profile.cover_image_path})`;
        } else {
            coverElement.style.backgroundImage = "";
        }

        // Обновление состояния кнопок удаления
        updateDeleteButtons();
    } catch (error) {
        console.error('Ошибка загрузки данных:', error);
        alert('Не удалось загрузить данные профиля. Попробуйте позже.');
    }
});