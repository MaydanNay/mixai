# import os
# import PyPDF2
# import docx
# import textract
# # from striprtf.striprtf import rtf_to_text
# # from odf.opendocument import load
# # from odf.text import P
# from bs4 import BeautifulSoup
# # import pytesseract
# # from pdf2image import convert_from_path

# def parse_document(file_path):
#     """
#     Извлекает текст из резюме в форматах PDF, DOCX, DOC, TXT, RTF, ODT, HTML.

#     :param file_path: Путь к файлу резюме.
#     :return: Извлеченный текст в виде строки.
#     :raises FileNotFoundError: Если файл не найден.
#     :raises ValueError: Если формат файла не поддерживается или возникла ошибка.
#     """
#     if not os.path.exists(file_path):
#         raise FileNotFoundError(f"Файл не найден: {file_path}")

#     _, ext = os.path.splitext(file_path)
#     ext = ext.lower()

#     try:
#         if ext == '.pdf':
#             with open(file_path, 'rb') as file:
#                 reader = PyPDF2.PdfReader(file)
#                 text = ''
#                 for page in reader.pages:
#                     text += page.extract_text()

#             # pages = convert_from_path(file_path)
#             # text = ''
#             # for page in pages:
#             #     text += pytesseract.image_to_string(page)
#             return text

#         elif ext == '.docx':
#             doc = docx.Document(file_path)
#             text = '\n'.join([para.text for para in doc.paragraphs])
#             return text

#         elif ext == '.doc':
#             text = textract.process(file_path).decode('utf-8')
#             return text

#         elif ext == '.txt':
#             with open(file_path, 'r', encoding='utf-8') as file:
#                 text = file.read()
#             return text

#         # elif ext == '.rtf':
#         #     with open(file_path, 'r') as file:
#         #         rtf = file.read()
#         #     text = rtf_to_text(rtf)
#         #     return text

#         # elif ext == '.odt':
#         #     doc = load(file_path)
#         #     text = '\n'.join([para.text for para in doc.getElementsByType(P)])
#         #     return text

#         elif ext == '.html':
#             with open(file_path, 'r', encoding='utf-8') as file:
#                 soup = BeautifulSoup(file, 'html.parser')
#             text = soup.get_text()
#             return text

#         else:
#             raise ValueError(f"Неподдерживаемый формат файла: {ext}")
#     except Exception as e:
#         raise ValueError(f"Ошибка при обработке файла {file_path}: {str(e)}")

# # Пример использования
# if __name__ == "__main__":
#     try:
#         text = parse_document('src/modules/bots/utils/test.pdf')
#         print(text)
#     except Exception as e:
#         print(f"Ошибка: {e}")