document.addEventListener('DOMContentLoaded', () => {
    // Существующий код для выпадающих списков
    const dropdowns = document.querySelectorAll('.input-dropdown');

    dropdowns.forEach(dropdown => {
        const button = dropdown.querySelector('.dropdown-btn');
        const list = dropdown.querySelector('.dropdown-list');
        const hiddenInput = dropdown.querySelector('input[type="hidden"]');
        const buttonText = button.querySelector('.btn-text');

        button.addEventListener('click', (e) => {
            e.preventDefault();
            dropdown.classList.toggle('open');
            dropdowns.forEach(otherDropdown => {
                if (otherDropdown !== dropdown) {
                    otherDropdown.classList.remove('open');
                }
            });
        });

        list.querySelectorAll('li').forEach(item => {
            item.addEventListener('click', () => {
                const value = item.getAttribute('data-value');
                buttonText.textContent = item.textContent;
                hiddenInput.value = value;
                button.classList.add('selected');
                dropdown.classList.remove('open');
            });
        });

        document.addEventListener('click', (e) => {
            if (!dropdown.contains(e.target) && !button.contains(e.target)) {
                dropdown.classList.remove('open');
            }
        });
    });

    // Новый код для обработки загрузки файла
    const fileInput = document.getElementById('document-upload');
    const documentList = document.getElementById('document-list');

    fileInput.addEventListener('change', () => {
        const file = fileInput.files[0];
        if (file) {
            const fileName = file.name;
            const fileType = fileName.split('.').pop().toLowerCase();

            // Проверяем, что файл в нужном формате
            if (fileType === 'xlsx' || fileType === 'xls') {
                const documentItem = documentList.querySelector('.document-item');
                documentItem.querySelector('.file-name').textContent = fileName;
                documentItem.querySelector('.file-type').textContent = 'Excel-файл';
                documentItem.querySelector('.delete-file-btn').setAttribute('data-filename', fileName);
                documentList.style.display = 'block'; // Показываем блок
            } else {
                showNotification('Пожалуйста, загрузите файл в формате .xlsx или .xls');
                fileInput.value = ''; // Очищаем input
            }
        }
    });

    // Обработка удаления файла
    documentList.querySelector('.delete-file-btn').addEventListener('click', () => {
        fileInput.value = ''; // Очищаем input
        documentList.querySelector('.file-name').textContent = '';
        documentList.querySelector('.file-type').textContent = '';
        documentList.querySelector('.delete-file-btn').setAttribute('data-filename', '');
        documentList.style.display = 'none'; // Скрываем блок
    });
});