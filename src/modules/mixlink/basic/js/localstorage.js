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



