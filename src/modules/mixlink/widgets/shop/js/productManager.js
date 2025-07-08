// Функция для создания товаров
function createProductCard(product, isPreview = false) {
    const card = document.createElement("div");
    card.classList.add("shop-item");
    card.dataset.id = product.id;

    // Выбираем URL. Если мы в режиме редактирования этой карточки — берём allFiles[0].url
    let thumbUrl;
    if (isPreview && currentEditIndex !== null && product.id === shopEditorModal.dataset.productId) {
        thumbUrl = allFiles[0]?.url || '/mixlink/widgets/images/defult_product.svg';
    } else {
        thumbUrl = product.images?.[0]?.url || '/mixlink/widgets/images/defult_product.svg';
    }

    const handleHtml = isPreview ? '' : '<span class="drag-handle">⋮⋮</span>';
    card.innerHTML = `
        ${handleHtml}
        <div class="product-image">
            <img src="${thumbUrl}" alt="${product.name}">
        </div>
        <div class="product-info">
            <p>${product.name}</p>
            <span>${parseFloat(product.price).toLocaleString()} ₸</span>
        </div>
    `;

    card.addEventListener("click", () => {
        if (isPreview) {
            openEditModal(product, products.findIndex(p => p.id === product.id));
        } else {
            openProductModal(product);
        }
    });

    return card;
}

// Функция для обновления товаров
function updateProductList() {
    const shopItemsContainer = document.getElementById("shop-items");
    const shopContentContainer = document.querySelector(".shop-content");
    if (!shopItemsContainer || !shopContentContainer) return;

    shopItemsContainer.innerHTML = "";
    shopContentContainer.innerHTML = "";

    if (!document.getElementById("add-new-product")) {
        // Воссоздаем кнопку "Добавить товар"
        const addButton = document.createElement("button");
        addButton.className = "add_product";
        addButton.id = "add-new-product";
        addButton.setAttribute("aria-label", "Добавить новый товар");
        addButton.innerHTML = '<img src="/mixlink/widgets/images/add_product.svg" alt="Добавить товар">';
        shopContentContainer.appendChild(addButton);
    }
    // Переопределяем addBtn и добавляем обработчик
    const newAddBtn = document.getElementById("add-new-product");
    newAddBtn.addEventListener("click", () => {
        resetEditForm();
        currentEditIndex = null;
        shopEditorModal.style.display = "block";
    });

    const emptyShopMessage = document.getElementById("empty-shop-message");
    if (emptyShopMessage) {
        emptyShopMessage.style.display = products.length === 0 ? "block" : "none";
    }

    products.slice() 
        // .sort((a, b) => new Date(b.created_at) - new Date(a.created_at))
        .sort((a, b) => {
            const ao = a.order, bo = b.order;
            if (ao != null && bo != null) return ao - bo;          // оба вручную упорядочены
            if (ao != null)                return -1;              // a упорядочен, b нет
            if (bo != null)                return  1;              // b упорядочен, a нет
            // оба без order — по дате (свежие первыми)
            return new Date(b.created_at) - new Date(a.created_at);
        })
        .forEach((product) => {
            shopItemsContainer.appendChild(createProductCard(product, false));
            shopContentContainer.appendChild(createProductCard(product, true));
        });
}

// Функция для получения товаров
async function fetchProducts(retries = 3) {
    // Показываем лоадер
    LoadingOverlay.show(shopEditorModal);

    for (let i = 0; i < retries; i++) {
        try {
            const response = await fetch('/mixlink/products', {
                method: 'GET',
                headers: {'Content-Type': 'application/json'},
            });
            if (!response.ok) {
                if (response.status === 401) {
                    window.location.href = "/business/login";
                    showNotification('Пожалуйста, войдите в систему');
                } else {
                    showNotification('Ошибка загрузки');
                    console.error("Ошибка загрузки продуктов:", response.status, response.statusText);
                }
                return;
            }
            const data = await response.json().catch(err => {
                console.error("Ошибка парсинга JSON:", err);
                return { products: [] };
            });
            console.log("Received data:", data);

            products = data.products || [];
            products.forEach((p, i) => {
                p.order = (p.order != null ? p.order : null);
            });
            updateProductList();
            return;
        } catch (error) {
            if (i === retries - 1) {
                console.error('Ошибка:', error);
                showNotification('Не удалось загрузить товары');
            }
            await new Promise(resolve => setTimeout(resolve, 1000));
        } finally {
            // Скрываем лоадер
            LoadingOverlay.hide(shopEditorModal);
        }
    }
}

// Функция для сохрания товаров
async function saveProduct(formData) {
    // Показываем лоадер
    LoadingOverlay.show(shopEditorModal);

    try {
        const response = await fetch('/mixlink/products/save', {
            method: 'POST',
            body: formData,
            credentials: 'include'
        });
        if (!response.ok) {
            if (response.status === 401) {
                window.location.href = "/business/login";
                showNotification('Пожалуйста, войдите в систему');
            } else {
                showNotification('Ошибка сервера. Попробуйте позже');
            }
            return;
        }
        const data = await response.json();
        products = data.products || [];
        updateProductList();

        shopEditorImageInput.value = "";
        shopEditorModal.style.display = "none";
        resetEditForm();
        currentEditIndex = null;

        if (typeof changeTab === "function") {
            changeTab("shop");
        }
    } catch (error) {
        console.error('Ошибка:', error);
        showNotification('Не удалось сохранить продукт');
    } finally{    
        // Скрываем лоадер
        LoadingOverlay.hide(shopEditorModal);
    }
}

// Функция для удаления товаров
async function deleteProduct(productId) {
    try {
        const response = await fetch('/mixlink/products/delete', {
            method: 'DELETE',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ product_id: productId }),
        });
        if (!response.ok) {
            if (response.status === 401) {
                window.location.href = "/business/login";
                showNotification('Пожалуйста, войдите в систему');
            } else {
                showNotification('Ошибка сервера. Попробуйте позже');
            }
            return;
        }
        const data = await response.json();
        products = data.products || [];
        updateProductList();

        showNotification("Товар удалён!");
        shopEditorModal.style.display = "none";
        resetEditForm();
        currentEditIndex = null;

        if (typeof changeTab === "function") {
            changeTab("shop");
        }
    } catch (error) {
        console.error('Ошибка:', error);
        showNotification('Не удалось удалить продукт');
    }
}

async function saveOrderOnServer(payload) {
    try {
        const res = await fetch('/mixlink/products/reorder', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ order: payload }),
            credentials: 'include'
        });
        if (!res.ok) throw new Error(`Ошибка ${res.status}`);
        showNotification('Порядок сохранён!');
    } catch (err) {
        console.error(err);
        showNotification('Не удалось сохранить порядок', 'error');
    }
}
