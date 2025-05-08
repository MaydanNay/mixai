document.addEventListener("DOMContentLoaded", function () {
    // Обработчик для кнопки "Войти в соцсети"
    const socialMediaBtn = document.querySelector(".connect-social-media");
    if (socialMediaBtn) {
      socialMediaBtn.addEventListener("click", function () {
        // Укажите нужный URL для страницы подключения соцсетей
        window.location.href = "/business/ai-staff/social-media/social-media.html";
      });
    }
    
    // Обработчик для кнопки "Подключить CRM"
    const crmBtn = document.querySelector(".connect-srm");
    if (crmBtn) {
      crmBtn.addEventListener("click", function () {
        // Укажите нужный URL для страницы подключения CRM
        window.location.href = "/business/ai-staff/connect-crm/connect-crm.html";
      });
    }
  });

document.addEventListener('DOMContentLoaded', () => {
  const buttons = document.querySelectorAll('.accordion-btn');

  buttons.forEach(btn => {
    btn.addEventListener('click', () => {
      const content = btn.nextElementSibling; // соседний .accordion-content

      // переключаем класс видимости
      content.classList.toggle('active');
      btn.classList.toggle('active');
    });
  });
});