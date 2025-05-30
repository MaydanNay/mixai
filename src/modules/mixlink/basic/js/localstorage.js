document.getElementById('save-product').addEventListener('click', () => {
    const title = document.getElementById('page-title').value;
    const pageDescription = document.getElementById('page-description').value;
    const name = document.getElementById('product-name').value;
    const productDescription = document.getElementById('product-description').value;
    const price = parseFloat(document.getElementById('product-price').value);
    const quantity = parseInt(document.getElementById('product-quantity').value);
    const imageFile = document.getElementById('product-image').files[0];

    if (!name || isNaN(price) || !quantity || !imageFile) {
        alert("Заполните все поля корректно!");
        return;
    }

    const pageData = {
        title: title,
        description: pageDescription
    };
    const productData = {
        name: name,
        description: productDescription,
        price: price,
        image: imageFile.name, // Сохраняем только имя файла
        quantity: quantity
    };

    localStorage.setItem('pageData', JSON.stringify(pageData));
    localStorage.setItem('productData', JSON.stringify(productData));
    alert('Данные сохранены локально!');
});

window.addEventListener('DOMContentLoaded', () => {
    const savedPageData = localStorage.getItem('pageData');
    if (savedPageData) {
        const pageData = JSON.parse(savedPageData);
        document.getElementById('page-title').value = pageData.title || '';
        document.getElementById('page-description').value = pageData.description || '';
    }

    const savedProductData = localStorage.getItem('productData');
    if (savedProductData) {
        const productData = JSON.parse(savedProductData);
        document.getElementById('product-name').value = productData.name || '';
        document.getElementById('product-description').value = productData.description || '';
        document.getElementById('product-price').value = productData.price || '';
        document.getElementById('product-quantity').value = productData.quantity || '';
        if (productData.image) {
            document.getElementById('preview-img').src = `/uploads/${productData.image}`; // Предполагается, что файл загружен на сервер
        }
    }
});

document.getElementById('save-button').addEventListener('click', async () => {
    const formData = new FormData();
    formData.append('title', document.getElementById('page-title').value);
    formData.append('description', document.getElementById('page-description').value);
    formData.append('links', JSON.stringify([])); // Добавьте реальные ссылки, если есть
    formData.append('widgets', JSON.stringify({})); // Добавьте реальные виджеты, если есть
    formData.append('avatar', document.getElementById('avatar-upload').files[0]);
    formData.append('cover', document.getElementById('cover-upload').files[0]);

    try {
        const response = await fetch('/mixlink/save', {
            method: 'POST',
            body: formData
        });

        if (response.ok) {
            const result = await response.json();
            window.location.href = result.url;
        } else {
            const error = await response.json();
            alert('Ошибка: ' + (error.detail || 'Не удалось сохранить'));
        }
    } catch (error) {
        console.error('Ошибка:', error);
        alert('Произошла ошибка при сохранении');
    }
});