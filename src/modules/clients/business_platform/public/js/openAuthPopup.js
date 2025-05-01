function openInstagramAuthPopup() {
    var width = 600;
    var height = 600;

    // Вычисляем позицию окна, чтобы оно открывалось по центру экрана
    var left = (screen.width / 2) - (width / 2);
    var top = (screen.height / 2) - (height / 2);

    // Открываем новое окно с заданными параметрами
    window.open('/auth/instagram', 'InstagramAuth', 'width=' + width + ',height=' + height + ',top=' + top + ',left=' + left);
}

function openWhatsAppAuthPopup() {
    FB.login(function(response) {
        if (response.authResponse) {
            fetch('/auth/whatsapp', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ accessToken: response.authResponse.accessToken })
            }).then(response => {
                if (response.ok) {
                    location.reload();
                } else {
                    return response.json().then(data => {
                        console.error('Ошибка подключения WhatsApp:', data);
                        alert('Не удалось подключить WhatsApp: ' + (data.detail || 'Неизвестная ошибка'));
                    });
                }
            }).catch(error => {
                console.error('Ошибка при отправке запроса:', error);
                alert('Произошла ошибка при подключении WhatsApp');
            });
        } else {
            alert('Вход отменен');
        }
    }, {scope: 'business_management,whatsapp_business_management'});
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
