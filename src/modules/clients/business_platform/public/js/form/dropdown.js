document.addEventListener("DOMContentLoaded", function () {
    const dropdownBtn = document.getElementById("business_niche_btn");
    const hiddenInput = document.getElementById("business_niche");
    const dropdownWrapper = dropdownBtn.closest(".input-dropdown");
    const dropdownList = dropdownWrapper.querySelector(".dropdown-list");
    const btnText = dropdownBtn.querySelector(".btn-text");
  
    // Открытие/закрытие списка
    dropdownBtn.addEventListener("click", function (e) {
        e.stopPropagation();
        dropdownWrapper.classList.toggle("open");
    });
  
    // Выбор опции
    dropdownList.querySelectorAll("li").forEach(item => {
        item.addEventListener("click", function () {
            const value = this.getAttribute("data-value");
            hiddenInput.value = value;
            btnText.textContent = value;
            dropdownWrapper.classList.remove("open");
            
            // Добавляем класс, чтобы изменить цвет текста выбранной ниши
            dropdownBtn.classList.add("selected");
        });
    });
  
    // Закрытие при клике вне
    document.addEventListener("click", function (e) {
        if (!dropdownWrapper.contains(e.target)) {
            dropdownWrapper.classList.remove("open");
        }
    });
});
  