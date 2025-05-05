// document.addEventListener("DOMContentLoaded", () => {
//     const modal = document.getElementById("modal");
//     const closeButton = document.getElementById("close-button");
  
//     // Функция для открытия модального окна
//     function openModal() {
//       modal.style.display = "block";
//     }
  
//     // Функция для закрытия модального окна
//     function closeModal() {
//       modal.style.display = "none";
//     }
  
//     // Закрываем по клику на кнопку закрытия
//     closeButton.addEventListener("click", closeModal);
  
//     // Закрываем по клику вне области модального контента
//     window.addEventListener("click", (event) => {
//       if (event.target === modal) {
//         closeModal();
//       }
//     });
  
//     // Пример: вешаем openModal на нерабочие кнопки
//     const inactiveButtons = document.querySelectorAll(".clients-button, .add-client-card, .education-section");
//     inactiveButtons.forEach((btn) => {
//       btn.addEventListener("click", openModal);
//     });
//   });
  