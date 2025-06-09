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

    const buttons = document.querySelectorAll('.accordion-btn');

    buttons.forEach(btn => {
        btn.addEventListener('click', () => {
            const content = btn.nextElementSibling;

            // переключаем класс видимости
            content.classList.toggle('active');
            btn.classList.toggle('active');
        });
    });



    const phoneContainer = document.getElementById("phone-container");
    const addPhoneBtn = document.getElementById("add-phone");
    let phoneIndex = document.querySelectorAll(".phone-row").length + 1;

    // Делегированное удаление
    phoneContainer.addEventListener("click", e => {
        if (e.target.classList.contains("delete-phone-btn")) {
            e.target.closest(".phone-row").remove();
        }
    });

    // Добавление номера телефона
    // addPhoneBtn.addEventListener("click", () => {
    //     const row = document.createElement("div");
    //     row.className = "phone-row";
    //     row.innerHTML = `
    //         <input type="text"
    //             name="business_phone_${phoneIndex}"
    //             placeholder="Введите номер телефона"
    //             required class="phone-input" />
    //         <button type="button" class="delete-phone-btn">✕</button>
    //     `;
    //     phoneContainer.appendChild(row);
    //     phoneIndex++;
    // });

    addPhoneBtn.addEventListener("click", () => {
        const row = document.createElement("div");
        row.className = "phone-row";
        row.innerHTML = `
            <input type="text" name="phones[]" placeholder="Введите номер телефона" required class="phone-input" />
            <button type="button" class="delete-phone-btn">✕</button>
        `;
        phoneContainer.appendChild(row);
        phoneIndex++;
    });

    // Удаление ссылки
    const linksContainer = document.getElementById("links-container");
    const addLinkBtn = document.getElementById("add-link");
    let linkIndex = linksContainer.querySelectorAll(".link-row").length + 1;

    linksContainer.addEventListener("click", e => {
        if (e.target.classList.contains("delete-link-btn")) {
            e.target.closest(".link-row").remove();
        }
    });

    // Добавление ссылки (обновить, чтобы оборачивало в .link-row)
    // addLinkBtn.addEventListener("click", () => {
    //     const row = document.createElement("div");
    //     row.className = "link-row";
    //     row.innerHTML = `
    //         <select name="link_type_${linkIndex}" class="link-type">
    //             <option value="website">Сайт</option>
    //             <option value="instagram">Instagram</option>
    //             <option value="whatsapp">WhatsApp</option>
    //             <option value="telegram">Telegram</option>
    //             <option value="other">Другое</option>
    //         </select>
    //         <input type="url"
    //             name="link_url_${linkIndex}"
    //             placeholder="Введите ссылку"
    //             required class="link-input" />
    //         <button type="button" class="delete-link-btn">✕</button>
    //     `;
    //     linksContainer.appendChild(row);
    //     linkIndex++;
    // });

    addLinkBtn.addEventListener("click", () => {
    const row = document.createElement("div");
    row.className = "link-row";
    row.innerHTML = `
        <select name="link_types[]" class="link-type">
            <option value="website">Сайт</option>
            <option value="instagram">Instagram</option>
            <option value="whatsapp">WhatsApp</option>
            <option value="telegram">Telegram</option>
            <option value="other">Другое</option>
        </select>
        <input type="url" name="link_urls[]" placeholder="Введите ссылку" required class="link-input" />
        <button type="button" class="delete-link-btn">✕</button>
    `;
    linksContainer.appendChild(row);
    linkIndex++;
});
});
