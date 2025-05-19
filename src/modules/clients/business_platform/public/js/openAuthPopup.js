function openInstagramAuthPopup() {
    var width = 600;
    var height = 600;

    // Вычисляем позицию окна, чтобы оно открывалось по центру экрана
    var left = (screen.width / 2) - (width / 2);
    var top = (screen.height / 2) - (height / 2);

    // Открываем новое окно с заданными параметрами
    window.open('/auth/instagram', 'InstagramAuth', 'width=' + width + ',height=' + height + ',top=' + top + ',left=' + left);
}

function openWabaPhoneRegisterPopup() {
    var width = 600;
    var height = 600;

    // Вычисляем позицию окна, чтобы оно открывалось по центру экрана
    var left = (screen.width / 2) - (width / 2);
    var top = (screen.height / 2) - (height / 2);

    // Открываем новое окно с заданными параметрами
    window.open('/business/waba/phone/register', 'WabaAuth', 'width=' + width + ',height=' + height + ',top=' + top + ',left=' + left);
}

function openPasifloraAuthPopup() {
    var width = 600;
    var height = 600;

    // Вычисляем позицию окна, чтобы оно открывалось по центру экрана
    var left = (screen.width / 2) - (width / 2);
    var top = (screen.height / 2) - (height / 2);
    
    // Открываем новое окно с заданными параметрами
    window.open('/auth/pasiflora', 'PasifloraAuth', 'width=' + width + ',height=' + height + ',top=' + top + ',left=' + left);
}


// // 1) Инициализация SDK
// window.fbAsyncInit = function() {
//     FB.init({
//         appId : '994026419363205',
//         autoLogAppEvents : true,
//         xfbml : true,
//         version : 'v22.0'
//     });
//   };
  
// // 2) Колбэк для получения exchangeable code
// function fbLoginCallback(response) {
//     if (response.authResponse && response.authResponse.code) {
//         const code = response.authResponse.code;
//         fetch('/oauth/whatsapp', {
//             method: 'POST',
//             credentials: 'include',
//             headers: { 'Content-Type': 'application/json' },
//             body: JSON.stringify({ code })
//         })
//         .then(res => {
//             if (!res.ok) throw new Error('Ошибка при обмене кода');
//             return res.json();
//         })
//         .then(data => {
//             console.log('WhatsApp подключён:', data);
//             window.location.replace('/business/waba/phone/register');
//         })
//         .catch(err => {
//             console.error('Ошибка при обмене кода:', err);
//             alert('Не удалось завершить регистрацию WhatsApp: ' + err.message);
//         });
//     } else {
//         console.error('Embedded Signup отменён или ошибка', response);
//         alert('Регистрация прервана');
//     }
// }

// // 3) Функция запуска Embedded Signup
// function openWhatsAppAuthPopup() {
//     FB.login(fbLoginCallback, {
//         config_id: '1226329279015707',
//         redirect_uri: 'https://mxr.kz/oauth/whatsapp',
//         response_type: 'code',
//         override_default_response_type: true,
//         scope: 'business_management,whatsapp_business_management',
//         extras: {
//             setup: {},
//             featureType: '',
//             sessionInfoVersion: '3'
//         }
//         });
//     }

// // 4) Ловим postMessage для asset-данных
// window.addEventListener('message', event => {
//         const allowed = ['https://www.facebook.com', 'https://web.facebook.com'];
//         if (!allowed.includes(event.origin)) return;

//         let data;
//         try {data = JSON.parse(event.data);} catch {return;}

//         if (data.type === 'WA_EMBEDDED_SIGNUP' && data.event === 'FINISH') {
//         } else if (data.event === 'CANCEL') {
//             console.warn("Signup cancelled at step:", data.data.current_step);
//         } else if (data.event === 'ERROR') {
//             console.error("Signup error:", data.data.error_message);
//         }

//         // Отправляем asset-данные на бэкенд
//         fetch('/oauth/whatsapp/assets', {
//             method: 'POST',
//             credentials: 'include',
//             headers: { 'Content-Type': 'application/json' },
//             body: JSON.stringify(data.data)
//         })
//         .then(res => {
//             if (!res.ok) throw new Error('Ошибка при отправке данных');
//             return res.json();
//         })
//         .then(result => {
//             console.log('Данные отправлены:', result)
//             window.location.replace('/business/waba/phone/register');
//         })
//         .catch(err => console.error('Ошибка при отправке asset-данных:', err));
//     }
// );




// 1) Инициализация Facebook SDK
window.fbAsyncInit = function() {
    FB.init({
        appId            : '994026419363205',
        autoLogAppEvents : true,
        xfbml           : true,
        version          : 'v22.0'
    });
};

// 2) Колбэк для получения exchangeable code
function fbLoginCallback(response) {
    if (response.authResponse && response.authResponse.code) {
        const code = response.authResponse.code;
        fetch('/oauth/whatsapp', {
            method: 'POST',
            credentials: 'include',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ code })
        })
        .then(res => {
            if (!res.ok) throw new Error('Ошибка при обмене кода');
            return res.json();
        })
        .then(data => {
            console.log('Код обменян, ждём asset-данные...');
            // НЕ редиректим здесь — ждём события FINISH и asset-данных
        })
        .catch(err => {
            console.error('Ошибка при обмене кода:', err);
            alert('Не удалось завершить регистрацию WhatsApp: ' + err.message);
        });
    } else {
        console.error('Embedded Signup отменён или ошибка', response);
        alert('Регистрация прервана');
    }
}

// 3) Функция запуска Embedded Signup
function openWhatsAppAuthPopup() {
    FB.login(fbLoginCallback, {
        config_id                  : '1226329279015707',
        redirect_uri               : 'https://mxr.kz/oauth/whatsapp',
        response_type              : 'code',
        override_default_response_type: true,
        scope                      : 'business_management,whatsapp_business_management',
        extras: {
            setup             : {},
            featureType       : '',
            sessionInfoVersion: '3'
        }
    });
}

// 4) Ловим postMessage для asset-данных и делаем редирект после FINISH
window.addEventListener('message', event => {
    const allowedOrigins = [
        'https://www.facebook.com',
        'https://web.facebook.com'
    ];
    if (!allowedOrigins.includes(event.origin)) return;

    let msg;
    try {
        msg = JSON.parse(event.data);
    } catch {
        return;
    }

    // Обрабатываем только embedded-signup события
    if (msg.type === 'WA_EMBEDDED_SIGNUP') {
        if (msg.event === 'FINISH') {
            // Пользователь успешно прошёл все шаги — отправляем asset-данные
            fetch('/oauth/whatsapp/assets', {
                method: 'POST',
                credentials: 'include',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(msg.data)
            })
            .then(res => {
                if (!res.ok) throw new Error('Ошибка при отправке asset-данных');
                return res.json();
            })
            .then(result => {
                console.log('Asset-данные сохранены:', result);
                // Перенаправляем пользователя на страницу регистрации телефона
                window.location.replace('/business/waba/phone/register');
            })
            .catch(err => {
                console.error('Ошибка при сохранении asset-данных:', err);
                alert('Не удалось завершить регистрацию WhatsApp: ' + err.message);
            });

        } else if (msg.event === 'CANCEL') {
            console.warn('Signup отменён на шаге:', msg.data.current_step);
            // Можно показать пользователю уведомление или оставить popup открытым
        } else if (msg.event === 'ERROR') {
            console.error('Ошибка во время signup:', msg.data.error_message);
            alert('Ошибка при регистрации WhatsApp: ' + msg.data.error_message);
        }
    }
});
