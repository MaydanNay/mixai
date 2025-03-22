function initPhoneInput() {
    // Фиксированный селектор для input и универсальный идентификатор формы:
    const phoneInput = document.querySelector("#phone");
    
    // Установлено для страниц с формой авторизации и регистрации
    const form = document.getElementById("loginForm") || document.getElementById("registerForm");

    const iti = window.intlTelInput(phoneInput, {
        initialCountry: "kz",
        preferredCountries: ["kz", "ru", "us"],
        customPlaceholder: function(selectedCountryPlaceholder, selectedCountryData) {
            return '+' + selectedCountryData.dialCode;
        },
        // Фиксированная страна "kz" без асинхронного запроса:
        geoIpLookup: function(callback) {
            callback("kz");
        },
        utilsScript: "https://cdnjs.cloudflare.com/ajax/libs/intl-tel-input/17.0.8/js/utils.js"
    });

    // Обработчик отправки формы: перед отправкой заменяем значение поля номера на формат intlTelInput
    if (form) {
        form.addEventListener("submit", function() {
            phoneInput.value = iti.getNumber();
        });
    }

    // Функция для установки фиксированного префикса
    function setFixedPrefix() {
        const prefix = '+' + iti.getSelectedCountryData().dialCode;
        if (!phoneInput.value.startsWith(prefix)) {
            phoneInput.value = prefix;
            phoneInput.setSelectionRange(prefix.length, prefix.length);
        }
    }

    phoneInput.addEventListener("focus", setFixedPrefix);
    phoneInput.addEventListener("countrychange", setFixedPrefix);

    phoneInput.addEventListener("input", function() {
        const prefix = '+' + iti.getSelectedCountryData().dialCode;
        let currentValue = phoneInput.value;
        if (!currentValue.startsWith(prefix)) {
            currentValue = prefix + currentValue.replace(/\D/g, '');
        } else {
            let afterPrefix = currentValue.slice(prefix.length).replace(/\D/g, '');
            afterPrefix = afterPrefix.slice(0, 10);
            currentValue = prefix + afterPrefix;
        }
        phoneInput.value = currentValue;
    });

    phoneInput.addEventListener("keydown", function(e) {
        const prefix = '+' + iti.getSelectedCountryData().dialCode;
        const caretPos = phoneInput.selectionStart;
        // Блокируем удаление префикса
        if ((e.key === "Backspace" || e.key === "Delete") && caretPos <= prefix.length) {
            e.preventDefault();
            return;
        }
        if (/\d/.test(e.key)) {
            const afterPrefix = phoneInput.value.slice(prefix.length).replace(/\D/g, '');
            if (afterPrefix.length >= 10) {
                e.preventDefault();
            }
        }
    });
}
