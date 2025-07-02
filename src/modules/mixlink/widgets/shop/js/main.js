document.addEventListener("DOMContentLoaded", function () {
    // Инициализация модалок и загрузка товаров
    initModalHandlers();
    fetchProducts();
    initProductModalHandlers();

    // Обработчики для окна "Магазин"
    if (closeShopButton) {
        closeShopButton.addEventListener("click", closeShopModal);
    }
    if (shopModal) {
        shopModal.addEventListener("click", (e) => {
            if (e.target === shopModal) closeShopModal();
        });
    }

    // Закрытие модалки просмотра товара по клику вне контента
    window.addEventListener("click", function (event) {
        if (event.target === productModal) productModal.style.display = "none";
    });

    async function handleCroppedAndSave(blob, formData) {
        // Добавляем кроп и остальные файлы единообразно
        formData.append("product_images", blob, "cropped_image.png");
        allFiles.forEach(({ file }) => {
            if (file) formData.append("product_images", file);
        });
        await saveProduct(formData);
        showNotification(formData.get("product_id") ? "Товар обновлен!" : "Товар добавлен!");
    }

    async function handlePlainAndSave(formData) {
        allFiles.forEach(({ file }) => {
            if (file) formData.append("product_images", file);
        });
        await saveProduct(formData);
        showNotification(formData.get("product_id") ? "Товар обновлен!" : "Товар добавлен!");
    }

    // Обработчики загрузки и обрезки изображений
    productImageInput.addEventListener("change", () => {
        Array.from(productImageInput.files).forEach(file => {
            const url = URL.createObjectURL(file);
            allFiles.push({ file, url, cropData: null });
        });
        renderThumbnails();

        // Обновляем главное превью
        previewImg.src = allFiles[0].url;
        previewImg.style.display = 'block';

        // Показываем кнопки «Настроить» и «Загрузить еще»
        cropImageBtn.style.display = addMoreBtn.style.display = 'inline-block';
        
        // Сбрасываем input
        productImageInput.value = "";
        
        // Сбрасываем cropper
        if (cropper) { cropper.destroy(); cropper = null; }
        isCropping = false;
        // mainImageBlob = null;
        cropImageBtn.textContent = "Настроить";
    });

    cropImageBtn.addEventListener("click", () => {
        if (!isCropping) {
            const img = previewImg;
            const imgAspect = img.naturalWidth / img.naturalHeight;
            const initCropBox = {};

            if (imgAspect === 1) {
                // квадратное: рамка — всё изображение
                initCropBox.width  = img.naturalWidth;
                initCropBox.height = img.naturalHeight;
                initCropBox.x = 0;
                initCropBox.y = 0;
            } else if (imgAspect > 1) {
                // ландшафт: рамка — по высоте всю, по ширине половину
                initCropBox.height = img.naturalHeight;
                initCropBox.width  = img.naturalWidth / 2;
                initCropBox.x = (img.naturalWidth - initCropBox.width) / 2;
                initCropBox.y = 0;
            } else {
                // портрет: рамка — по ширине всю, по высоте половину
                initCropBox.width  = img.naturalWidth;
                initCropBox.height = img.naturalHeight / 2;
                initCropBox.x = 0;
                initCropBox.y = (img.naturalHeight - initCropBox.height) / 2;
            }
            previewLabel.removeAttribute("for");

            // Если у нас уже есть cropData — используем его
            const existingData = allFiles[0].cropData;
            cropper = new Cropper(img, {
                aspectRatio: 1,
                viewMode: 2,
                autoCropArea: 0,
                ready() {
                    if (existingData) this.setData(existingData);
                    else this.setCropBoxData(initCropBox);
                }
            });

            cropImageBtn.textContent = "Сохранить";
            isCropping = true;
            addMoreBtn.disabled = true;
        } else {
            const canvas = cropper.getCroppedCanvas();
            const cropData = cropper.getData(); 
            canvas.toBlob(blob => {
                const croppedFile = new File([blob], "cropped.png", { type: "image/png" });
                const croppedUrl  = URL.createObjectURL(blob);
                
                // Обновляем первое изображение
                allFiles[0] = { 
                    file: croppedFile, 
                    url: croppedUrl, 
                    cropData: cropData 
                };

                previewLabel.setAttribute("for", "product-image-input");
                previewImg.src = croppedUrl;
                renderThumbnails();
                
                // Завершаем режим
                cropper.destroy();
                cropper = null;
                isCropping = false;
                cropImageBtn.textContent = "Настроить";
                addMoreBtn.disabled = false;
            }, "image/png");
        }


        //     previewLabel.removeAttribute("for");
        //     addMoreBtn.disabled = true;
        //     cropper = new Cropper(previewImg, {
        //         aspectRatio: 1,                // Соотношение сторон кадра (1 = квадрат)
        //         viewMode: 2,                   // Режим отображения (0–3): 2 — ограничивает области кадрирования внутри родительского контейнера
        //         dragMode: 'none',             // Режим перетаскивания (crop, move, none): 'none' — без перемещения изображения
        //         movable: false,                // Возможность перемещения изображения внутри контейнера
        //         scalable: false,               // Возможность масштабирования изображения (горизонтально/вертикально)
        //         zoomable: false,               // Возможность zoom in/out (приближения/отдаления)
        //         rotatable: false,              // Возможность поворота изображения
        //         cropBoxMovable: true,          // Возможность перемещения рамки кадрирования
        //         cropBoxResizable: true,        // Возможность изменения размера рамки кадрирования
        //         toggleDragModeOnDblclick: false, // Смена режимов dragMode при двойном клике (отключено)
        //         ready() {
        //             this.setCropBoxData({ width: 380, height: 300 });
        //         }
        //     });
        //     cropImageBtn.textContent = "Сохранить";
        //     isCropping = true;
        // } else {
        //     cropper.getCroppedCanvas().toBlob(blob => {
        //         const croppedFile = new File([blob], "cropped.png", { type: "image/png" });
        //         const croppedUrl  = URL.createObjectURL(blob);
                
        //         // обновляем первый элемент allFiles
        //         allFiles[0] = { file: croppedFile, url: croppedUrl };

        //         // обновляем большое превью
        //         previewImg.src = croppedUrl;

        //         // чистим cropper
        //         cropper.destroy();
        //         cropper = null;
        //         isCropping = false;
        //         cropImageBtn.textContent = "Настроить";
        //         addMoreBtn.disabled = false;
        //         previewLabel.setAttribute("for", "product-image-input");

        //         renderThumbnails();
        //     }, 'image/png');
        // }
    });
   addMoreBtn.addEventListener("click", () => productImageInput.click());

    // Обработчики для редактирования товара
    if (closeEditModalButton) {
        closeEditModalButton.addEventListener("click", function () {
            editProductModal.style.display = "none";
            resetEditForm();
            if (cropper) cropper.destroy(); cropper = null;
            currentEditIndex = null;
        });
    }

    // Обработчики для сохранения товара
    let isSaving = false;
    if (saveProductButton) {
        saveProductButton.addEventListener("click", async () => {
            if (isSaving) return;
            isSaving = true;
            saveProductButton.disabled = true;

            const formData = new FormData();
            const productId = editProductModal.dataset.productId || null;
            if (productId) formData.append('product_id', productId);

            const name = productNameInput.value.trim();
            if (!name) { showNotification("Введите название товара / услуги"); return; }
            formData.append('product_name', name);

            const price = parseFloat(productPriceInput.value.trim()) || 0;
            if (price <= 0) { showNotification("Укажите стоимость товара / услуги"); return; }
            formData.append('product_price', price);

            const quantity = parseInt(productQuantityInput.value.trim(), 10) || 1;
            if (quantity <= 0) { showNotification("Количество должно быть не меньше 1"); return; }
            formData.append('product_quantity', quantity);

            const description = productDescInput.value.trim();
            formData.append('product_description', description);
            
            // Если пользователь вырезал изображение — ждём blob, иначе отправляем сразу
            try {
                if (cropper) {
                    const blob = await new Promise(resolve =>
                        cropper.getCroppedCanvas().toBlob(resolve, "image/png")
                    );
                    await handleCroppedAndSave(blob, formData);
                // } else if (allFiles.length) {
                //     await handlePlainAndSave(formData);
                } else {
                    await handlePlainAndSave(formData);
                }
            } catch (e) {
                console.error(e);
                showNotification("Не удалось сохранить товар");
            } finally {
                isSaving = false;
                saveProductButton.disabled = false;
                editProductModal.style.display = "none";
                resetEditForm();
            }
        });
    }

    // Обработчики для удаления товара
    if (deleteButton) {
        deleteButton.addEventListener("click", () => {
            const productId = editProductModal.dataset.productId;
            if (!productId) { showNotification("Продукт не найден для удаления"); return; }
            deleteProduct(productId)
        });
    }
});
