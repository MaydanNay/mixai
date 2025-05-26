// ✅ Сохранение данных о странице (title, description)
document.getElementById('save-page-button').addEventListener('click', () => {
    const title = document.getElementById('page-title').value;
    const description = document.getElementById('page-description').value;

    const pageData = {
        title: title,
        description: description
    };

    localStorage.setItem('pageData', JSON.stringify(pageData));
    alert('Данные о странице сохранены!');
});

// ✅ Сохранение данных о товаре (name, description, price, image, quantity)
document.getElementById('save-product-button').addEventListener('click', () => {
    const name = document.getElementById('product-name').value;
    const description = document.getElementById('product-description').value;
    const price = parseFloat(document.getElementById('product-price').value);
    const image = document.getElementById('product-image').value;
    const quantity = parseInt(document.getElementById('product-quantity').value);

    if (!name || isNaN(price) || !image || isNaN(quantity)) {
        alert("Заполните все поля корректно!");
        return;
    }

    const productData = {
        name: name,
        description: description,
        price: price,
        image: image,
        quantity: quantity
    };

    localStorage.setItem('productData', JSON.stringify(productData));
    alert('Данные о товаре сохранены!');
});

// ✅ Загрузка данных при загрузке страницы
window.addEventListener('DOMContentLoaded', () => {
    // Загружаем данные о странице
    const savedPageData = localStorage.getItem('pageData');
    if (savedPageData) {
        const pageData = JSON.parse(savedPageData);
        document.getElementById('page-title').value = pageData.title || '';
        document.getElementById('page-description').value = pageData.description || '';
    }

    // Загружаем данные о товаре
    const savedProductData = localStorage.getItem('productData');
    if (savedProductData) {
        const productData = JSON.parse(savedProductData);
        document.getElementById('product-name').value = productData.name || '';
        document.getElementById('product-description').value = productData.description || '';
        document.getElementById('product-price').value = productData.price || '';
        document.getElementById('product-image').value = productData.image || '';
        document.getElementById('product-quantity').value = productData.quantity || '';
    }
});






// 1. Генерация или получение уникального идентификатора страницы
function getUserId() {
  let userId = localStorage.getItem('mixlink_userId');
  if (!userId) {
    // если не было — создаём новый «slug»
    userId = Math.random().toString(36).substr(2, 9);
    localStorage.setItem('mixlink_userId', userId);
  }
  return userId;
}

// 2. Сбор всех данных со страницы
function collectPageData(userId) {
  // заголовок и описание
  const title = document.getElementById('page-title').value;
  const description = document.getElementById('page-description').value;

  // пример сбора ссылок
  const links = Array.from(
    document.querySelectorAll('.saved-links-container .link-item')
  ).map(el => ({
    title: el.dataset.title,
    url:   el.dataset.url
  }));

  // TODO: аналогично собираете виджеты, аватар, обложку и т.д.
  // Для примера — пустой объект:
  const widgets = {};

  return { userId, title, description, links, widgets };
}

// 3. Сохранение в localStorage
function saveToCache(data) {
  const key = 'mixlink_data_' + data.userId;
  localStorage.setItem(key, JSON.stringify(data));
}

// 4. Обработчик кнопки «Сохранить»
document
  .getElementById('save-button')
  .addEventListener('click', () => {
    const userId = getUserId();
    const payload = collectPageData(userId);
    saveToCache(payload);

    // 5. Перенаправление на персональную страницу
    window.location.href = `/mixlink/${userId}`;
  });




