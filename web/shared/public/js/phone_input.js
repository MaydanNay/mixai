/**
 * Инициализирует intlTelInput для элемента ввода номера телефона
 * @param {Object} config - Конфигурация
 * @param {string} config.inputSelector - Селектор для phone input (по умолчанию "#phone")
 * @param {string} config.formId - Идентификатор формы для добавления обработчика submit
 * @param {string} config.initialCountry - Начальная страна (например, "KZ" или "auto")
 * @param {string} config.fallbackCountry - Страна по умолчанию для geoIpLookup при ошибке
 */

function initPhoneInput(config) {
    const phoneInput = document.querySelector(config.inputSelector || "#phone");
    const iti = window.intlTelInput(phoneInput, {
        initialCountry: config.initialCountry || "KZ",
        customPlaceholder: function(selectedCountryPlaceholder, selectedCountryData) {
            return '+' + selectedCountryData.dialCode;
        },
        geoIpLookup: function(callback) {
            fetch("https://ipinfo.io/json?token=2b1c091084a5c6")
                .then(resp => resp.json())
                .then(resp => {
                    const countryCode = resp && resp.country ? resp.country.toLowerCase() : "KZ";
                    callback(countryCode);
                })
                .catch(() => {
                    callback(config.fallbackCountry || "KZ");
                });
        },
        utilsScript: "https://cdnjs.cloudflare.com/ajax/libs/intl-tel-input/17.0.8/js/utils.js"
    });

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
            let afterPrefix = currentValue.slice(prefix.length);
            afterPrefix = afterPrefix.replace(/\D/g, '');
            currentValue = prefix + afterPrefix;
        }
        phoneInput.value = currentValue;
    });

    phoneInput.addEventListener("keydown", function(e) {
        const prefix = '+' + iti.getSelectedCountryData().dialCode;
        const caretPos = phoneInput.selectionStart;
        if ((e.key === "Backspace" || e.key === "Delete") && caretPos <= prefix.length) {
            e.preventDefault();
        }
    });

    if (config.formId) {
        document.getElementById(config.formId).addEventListener("submit", function() {
            phoneInput.value = iti.getNumber();
        });
    }
}
