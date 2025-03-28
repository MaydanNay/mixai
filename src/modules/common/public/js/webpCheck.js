// Функция для проверки поддержки WebP
function checkWebPSupport(callback) {
    var img = new Image();
    img.onload = function() {
        callback(true);
    };
    img.onerror = function() {
        callback(false);
    };
    img.src = "data:image/webp;base64,UklGRiIAAABXRUJQVlA4TCEAAAAvAAAAAAfQ//73v/+BiOh/AAA=";
}

// Функция инициализации проверки поддержки WebP
function initWebPDetection() {
    checkWebPSupport(function(supported) {
        if (supported) {
            document.body.classList.add('webp');
        } else {
            document.body.classList.add('no-webp');
        }
    });
}
