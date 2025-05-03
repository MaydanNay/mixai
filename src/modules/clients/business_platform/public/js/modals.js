// // Функция для открытия модального окна по id
// function openModal(id) {
//     document.getElementById(id).style.display = 'block';
// }

// // Функция для закрытия модального окна по id
// function closeModal(id) {
//     document.getElementById(id).style.display = 'none';
// }

// // Обработчики кликов для открытия/закрытия модальных окон
// document.getElementById('ai').addEventListener('click', function() {
//     openModal('ai-modal');
// });

// // Закрытие через крестики
// document.querySelectorAll('.close').forEach(function(closeBtn) {
//     closeBtn.addEventListener('click', function() {
//         var modalId = this.getAttribute('data-modal');
//         closeModal(modalId);
//     });
// });

// // Закрытие модального окна при клике вне его контента
// window.addEventListener('click', function(event) {
//     document.querySelectorAll('.modal').forEach(function(modal) {
//         if (event.target == modal) {
//             modal.style.display = 'none';
//         }
//     });
// });

// // Глобальные переменные для хранения данных из первых двух форм
// let businessData1 = {};
// let businessData2 = {};
// let businessData3 = {};

// // Обработка отправки формы первой модальной формы
// document.getElementById('business-data-form').addEventListener('submit', function(event) {
//     event.preventDefault();
//     // Сохранение данных первой формы
//     businessData1 = {
//         business_country_city: document.getElementById('business_country_city').value,
//         business_name: document.getElementById('business_name').value,
//         business_niche: document.getElementById('business_niche').value,
//         business_product: document.getElementById('business_product').value,
//         business_description: document.getElementById('business_description').value
//     };
//     console.log("Данные 1 формы:", businessData1);
//     closeModal('ai-modal');
//     openModal('ai-modal-step2');
// });

// // Обработка отправки формы второй модальной формы
// document.getElementById('business-data-form-step2').addEventListener('submit', function(event) {
//     event.preventDefault();
//     // Сохранение данных второй формы
//     businessData2 = {
//         business_address: document.getElementById('business_address').value,
//         business_hours: document.getElementById('business_hours').value,
//         business_days: document.getElementById('business_days').value,
//         business_delivery: document.getElementById('business_delivery').value,
//         business_payment: document.getElementById('business_payment').value,
//         business_payment_type: document.getElementById('business_payment_type').value
//     };
//     console.log("Данные 2 формы:", businessData2);
//     closeModal('ai-modal-step2');
//     openModal('ai-modal-step3');
// });

// // Обработка отправки формы третьей модальной формы
// document.getElementById('business-data-form-step3').addEventListener('submit', async function(event) {
//     event.preventDefault();
//     // Сохранение данных третьей формы
//     businessData3 = {
//         business_phone: document.getElementById('business_phone').value,
//         business_website: document.getElementById('business_website').value,
//         business_instagram: document.getElementById('business_instagram').value,
//         business_whatsapp: document.getElementById('business_whatsapp').value,
//         business_telegram: document.getElementById('business_telegram').value
//     };
//     console.log("Данные 3 формы:", businessData3);
//     closeModal('ai-modal-step3');

//     // Объединяем данные из всех форм в один объект
//     const allBusinessData = {
//         ...businessData1,
//         ...businessData2,
//         ...businessData3
//     };

//     // Показываем модальное окно загрузки
//     openModal('loading-modal');

//     // Отправка данных на сервер через POST-запрос
//     try {
//         const response = await fetch('/business/dashboard/update_data', {
//             method: 'POST',
//             headers: {
//                 'Content-Type': 'application/json'
//             },
//             body: JSON.stringify(allBusinessData)
//         });
//         const result = await response.json();
//         console.log("Ответ сервера:", result);
//     } catch (error) {
//         console.error("Ошибка приотправке данных:", error);
//     }

//     // Имитируем загрузку в 5 секунд, затем закрываем окно загрузки и открываем окно успеха
//     setTimeout(function() {
//         closeModal('loading-modal');
//         openModal('success-modal');
//     }, 5000);
// });

// // Обработка клика на кнопку "Перейти" в модальном окне успеха
// document.getElementById('go-to-dashboard').addEventListener('click', function() {
//     window.location.href = '/bussines/dashboard';
// });
























// document.addEventListener('DOMContentLoaded', () => {
//     const btn   = document.getElementById('business_niche_btn');
//     const list  = document.getElementById('business_niche_list');
//     const input = document.getElementById('business_niche');
  
//     // Показать/скрыть список
//     btn.addEventListener('click', e => {
//       e.stopPropagation();
//       list.style.display = list.style.display === 'block' ? 'none' : 'block';
//     });
  
//     // Выбор опции
//     list.querySelectorAll('li').forEach(li => {
//       li.addEventListener('click', e => {
//         const val = li.getAttribute('data-value');
//         btn.querySelector('.btn-text').textContent = val;
//         input.value = val;
//         list.style.display = 'none';
//       });
//     });
  
//     // Закрыть, если кликнули вне
//     document.addEventListener('click', () => {
//       list.style.display = 'none';
//     });
//   });
  