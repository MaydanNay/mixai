import os
import PyPDF2
import docx
import textract

def parse_document(file_path):
    """
    Извлекает текст из резюме в форматах PDF, DOCX или DOC.

    :param file_path: Путь к файлу резюме.
    :return: Извлеченный текст в виде строки.
    :raises FileNotFoundError: Если файл не найден.
    :raises ValueError: Если формат файла не поддерживается.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Файл не найден: {file_path}")

    _, ext = os.path.splitext(file_path)
    ext = ext.lower()

    if ext == '.pdf':
        with open(file_path, 'rb') as file:
            reader = PyPDF2.PdfReader(file)  # Заменили PdfFileReader на PdfReader
            text = ''
            for page in reader.pages:  # Итерируемся по reader.pages
                text += page.extract_text()  # Используем extract_text()
        return text

    elif ext == '.docx':
        doc = docx.Document(file_path)
        text = '\n'.join([para.text for para in doc.paragraphs])
        return text

    elif ext == '.doc':
        text = textract.process(file_path).decode('utf-8')
        return text

    else:
        raise ValueError(f"Неподдерживаемый формат файла: {ext}")

# Пример использования
if __name__ == "__main__":
    try:
        text = parse_document('src/modules/bots/utils/obrazec_rez.pdf')
        print(text)
    except Exception as e:
        print(f"Ошибка: {e}")