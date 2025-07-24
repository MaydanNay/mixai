function initPhoneInput() {
    const phoneInput = document.querySelector("#phone");
    const form = document.getElementById("loginForm") || document.getElementById("registerForm");

    const iti = window.intlTelInput(phoneInput, {
        initialCountry: "kz",
        onlyCountries: ["kz", "ru", "uz", "kg", "by", "ua"], 
        separateDialCode: false,
        customPlaceholder: function(selectedCountryPlaceholder, selectedCountryData) {
            return '+' + selectedCountryData.dialCode;
        },
        geoIpLookup: function(callback) {
            callback("kz");
        },
        utilsScript: "https://cdnjs.cloudflare.com/ajax/libs/intl-tel-input/17.0.8/js/utils.js"
    });

    if (form) {
        form.addEventListener("submit", function() {
            phoneInput.value = iti.getNumber();
        });
    }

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