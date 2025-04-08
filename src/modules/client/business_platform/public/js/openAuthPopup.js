function openInstagramAuthPopup() {
    var width = 600;
    var height = 600;

    // Вычисляем позицию окна, чтобы оно открывалось по центру экрана
    var left = (screen.width / 2) - (width / 2);
    var top = (screen.height / 2) - (height / 2);
    
    // Открываем новое окно с заданными параметрами
    window.open('/auth/instagram', 'InstagramAuth', 'width=' + width + ',height=' + height + ',top=' + top + ',left=' + left);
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
