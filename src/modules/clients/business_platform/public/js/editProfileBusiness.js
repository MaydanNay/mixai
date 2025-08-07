// function updateDeleteButtons() {
//     const avatarImage = document.querySelector('.avatar');
//     const coverElement = document.querySelector('.profile-cover-image');
//     const removeAvatarBtn = document.getElementById('remove-avatar-btn');
//     const removeCoverBtn = document.getElementById('remove-cover-btn');

//     removeAvatarBtn.style.display = avatarImage.src.includes("default-avatar.svg") ? "none" : "flex";
//     removeCoverBtn.style.display = (coverElement.style.backgroundImage && coverElement.style.backgroundImage !== "none") ? "flex" : "none";
// }

// document.addEventListener("DOMContentLoaded", async function () {
//     try {
//         const response = await fetch('/business/profile-data');
//         if (!response.ok) {
//             throw new Error('Не удалось загрузить данные профиля');
//         }
//         const profile = await response.json();

//         // Заполнение полей формы
//         document.getElementById("username").value = profile.username || "";
//         document.getElementById("mxr").value = profile.mxr || "";
//         document.getElementById("fullname").value = profile.fullname || "";
//         document.getElementById("phone").value = profile.phone || "";
//         document.getElementById("email").value = profile.email || "";
//         document.getElementById("city").value = profile.city || "";
        
//         // Установка изображений
//         const avatarImage = document.querySelector('.avatar');
//         const coverElement = document.querySelector('.profile-cover-image');
//         if (profile.avatar_image) {
//             avatarImage.src = profile.avatar_image;
//         } else {
//             avatarImage.src = "/common/images/default-avatar.svg";
//         }
//         if (profile.cover_image) {
//             coverElement.style.backgroundImage = `url(${profile.cover_image})`;
//         } else {
//             coverElement.style.backgroundImage = "";
//         }

//         // Обновление состояния кнопок удаления
//         updateDeleteButtons();

//     } catch (error) {
//         console.error('Ошибка загрузки данных:', error);
//         showNotification('Не удалось загрузить данные профиля. Попробуйте позже.');
//     }
// });