document.addEventListener("DOMContentLoaded", function () {
    // Инициализация дропдауна для выбора стиля общения AI
    const botStyleBtn = document.getElementById("bot_style_btn");
    const botStyleDropdown = document.getElementById("bot_style_list");
    const botStyleInput = document.getElementById("bot_style");
    const botStyleBtnText = botStyleBtn.querySelector(".btn-text");
  
    botStyleBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      // Переключаем отображение выпадающего списка
      botStyleDropdown.style.display = botStyleDropdown.style.display === "block" ? "none" : "block";
    });
  
    // Обработка выбора опций из выпадающего списка
    botStyleDropdown.querySelectorAll("li").forEach(function (item) {
      item.addEventListener("click", function () {
        const value = this.getAttribute("data-value");
        botStyleBtnText.textContent = this.textContent;
        botStyleInput.value = value;
        botStyleDropdown.style.display = "none";
      });
    });
  
    // Закрывать дропдаун при клике вне него
    document.addEventListener("click", function () {
      botStyleDropdown.style.display = "none";
    });
  });
  