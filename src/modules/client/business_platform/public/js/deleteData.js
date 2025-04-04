// document.addEventListener("DOMContentLoaded", function () {
//     const avatarInput = document.getElementById("avatar-upload");
//     const avatarImage = document.querySelector(".avatar");
//     const removeAvatarBtn = document.querySelector(".remove-avatar-btn");

//     const coverInput = document.getElementById("cover-upload");
//     const coverImage = document.querySelector(".profile-cover-image");
//     const removeCoverBtn = document.querySelector(".remove-cover-btn");

//     // Функция для предпросмотра изображения
//     function previewImage(input, imageElement) {
//         const file = input.files[0];
//         if (file) {
//             const reader = new FileReader();
//             reader.onload = function (e) {
//                 if (imageElement.tagName === "IMG") {
//                     imageElement.src = e.target.result;
//                 } else {
//                     imageElement.style.backgroundImage = `url(${e.target.result})`;
//                 }
//             };
//             reader.readAsDataURL(file);
//         }
//     }

//     // Обработчики загрузки изображений
//     avatarInput.addEventListener("change", function () {
//         previewImage(avatarInput, avatarImage);
//     });

//     coverInput.addEventListener("change", function () {
//         previewImage(coverInput, coverImage);
//     });

//     // Удаление аватара
//     removeAvatarBtn.addEventListener("click", async function () {
//         try {
//             const response = await fetch("/business-delete-avatar", { method: "POST" });
//             if (response.ok) {
//                 avatarImage.src = "/common/images/defult-avatar.svg";
//                 avatarInput.value = "";
//                 removeAvatarBtn.style.display = "none";
//             } else {
//                 alert("Ошибка при удалении аватара");
//             }
//         } catch (error) {
//             console.error("Ошибка:", error);
//             alert("Не удалось удалить аватар");
//         }
//     });

//     // Удаление обложки
//     removeCoverBtn.addEventListener("click", async function () {
//         try {
//             const response = await fetch("/business-delete-cover", { method: "POST" });
//             if (response.ok) {
//                 coverImage.style.backgroundImage = "";
//                 coverInput.value = "";
//                 removeCoverBtn.style.display = "none";
//             } else {
//                 alert("Ошибка при удалении обложки");
//             }
//         } catch (error) {
//             console.error("Ошибка:", error);
//             alert("Не удалось удалить обложку");
//         }
//     });
// });