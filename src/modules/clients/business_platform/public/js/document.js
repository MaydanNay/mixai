const uploadArea = document.getElementById('upload-area');
const fileInput = document.getElementById('document-upload');
const documentList = document.getElementById('document-list');

const allowedExtensions = ['pdf', 'docx', 'xlsx', 'xls', 'csv', 'pptx', 'txt'];

uploadArea.addEventListener('click', () => fileInput.click());

uploadArea.addEventListener('dragover', (e) => {
    e.preventDefault();
    uploadArea.style.borderColor = '#aaa';
});

uploadArea.addEventListener('dragleave', () => {
    uploadArea.style.borderColor = '#555';
});

uploadArea.addEventListener('drop', (e) => {
    e.preventDefault();
    uploadArea.style.borderColor = '#555';
    handleFiles(e.dataTransfer.files);
});

fileInput.addEventListener('change', () => {
    handleFiles(fileInput.files);
});

function handleFiles(files) {
    [...files].forEach(file => {
        const extension = file.name.split('.').pop().toLowerCase();

        if (!allowedExtensions.includes(extension)) {
            showNotification(`Файл "${file.name}" имеет недопустимое расширение. Разрешены только: .pdf, .docx`);
            return;
        }

        // Выбор иконки по расширению
        let iconPath = '/common/images/doc.svg'; // по умолчанию для .docx
        if (extension === 'pdf') {
            iconPath = '/common/images/pdf.svg'; // замените на путь к вашей pdf-иконке
        }

        const item = document.createElement('div');
        item.className = 'document-item';
        item.innerHTML = `
            <div class="file-icon">
                <img src="${iconPath}" alt="${extension}" />
            </div>
            <div class="file-info">
                <span class="file-name">${file.name}</span>
                <span class="file-type">Документ</span>
            </div>
            <button type="button" class="delete-file-btn">
                <img src="/common/images/delete.svg" alt="delete" />
            </button>
        `;
        item.querySelector('.delete-file-btn').addEventListener('click', () => {
            item.remove();
        });
        documentList.appendChild(item);
    });
}

