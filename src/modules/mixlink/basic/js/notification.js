// Функция для отображения уведомления
function showNotification(message) {
    const notificationContainer = document.querySelector(".notification-container") || createNotificationContainer();
    const notification = document.createElement("div");
    notification.classList.add("notification");
    notification.innerHTML = `
        ${message}
        <button class="close-btn">×</button>
    `;
    notificationContainer.appendChild(notification);

    notification.querySelector(".close-btn").addEventListener("click", function () {
        notification.remove();
    });

    setTimeout(() => {
        notification.remove();
    }, 10000);
}

// Функция для создания контейнера уведомлений
function createNotificationContainer() {
    const container = document.createElement("div");
    container.classList.add("notification-container");
    document.body.appendChild(container);
    return container;
}