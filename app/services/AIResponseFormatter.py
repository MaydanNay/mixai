import re
import logging
import textwrap
from typing import List, Dict, Optional

class AIResponseFormatter:
    # Паттерн для поиска URL изображений
    IMAGE_URL_PATTERN = re.compile(r'https?://\S+\.(?:jpg|jpeg|png|gif|bmp|webp)', re.IGNORECASE)
    # Паттерн для удаления лишних символов форматирования
    CLEAN_PATTERN = re.compile(r'(\*\*|\*|\'|"|\|)')

    @classmethod
    def clean_text(cls, text: Optional[str]) -> str:
        """
        Очищает текст:
          1. Заменяет табуляции на пробелы.
          2. Удаляет символы форматирования (например, звездочки, кавычки, вертикальные черты).
          3. Сводит повторяющиеся пробелы к одному.
          4. Разбивает текст на абзацы по одному или более переводам строки.
          5. Если абзац заканчивается двоеточием, объединяет его с последующим, удаляя двоеточие.
          6. Отбрасывает абзацы, состоящие только из двоеточия.
          7. Объединяет абзацы с разделителем "\n\n".
          8. Преобразует markdown-ссылки вида [ URL ]( URL ) в простой URL.
        """
        if not text:
            return ""
        # 1. Заменяем табуляции на пробелы
        text = text.replace("\t", " ")
        # 2. Удаляем символы форматирования
        text = cls.CLEAN_PATTERN.sub('', text)
        # 3. Сводим несколько пробелов к одному
        text = re.sub(r' +', ' ', text)
        text = text.strip()
        # 4. Разбиваем на абзацы (по одному или более пустым строкам)
        paragraphs = re.split(r'\n\s*\n+', text)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]
        # 5. Обрабатываем абзацы – если абзац заканчивается двоеточием, объединяем его с последующим
        merged = []
        i = 0
        while i < len(paragraphs):
            if i < len(paragraphs) - 1 and paragraphs[i].endswith(':'):
                merged.append(paragraphs[i].rstrip(':').strip() + " " + paragraphs[i+1])
                i += 2
            else:
                merged.append(paragraphs[i])
                i += 1
        # 6. Отбрасываем абзацы, состоящие только из двоеточия (если вдруг таковые остались)
        merged = [p for p in merged if p != ":"]
        # 7. Объединяем абзацы через два перевода строки
        result = "\n\n".join(merged)
        # 8. Преобразуем markdown-ссылки вида [ URL ]( URL ) в простой URL.
        def replace_markdown_link(match):
            return match.group("url").strip()
        result = re.sub(r'\[\s*(?P<url>https?://[^\]]+?)\s*\]\(\s*(?P=url)\s*\)', replace_markdown_link, result)
        return result

    @classmethod
    def extract_image_url_from_line(cls, line: str) -> Optional[str]:
        """
        Извлекает URL изображения из строки, если он присутствует.
        """
        match = cls.IMAGE_URL_PATTERN.search(line)
        if match:
            return match.group(0).strip()
        return None

    @staticmethod
    def split_into_blocks(text: str) -> List[str]:
        """
        Разбивает текст на блоки.
        Если присутствует символ '|', сначала разбивает по нему, затем каждый блок дополнительно
        разделяет по двойным переводам строки.
        Если разделителя '|' нет, просто разбивает по двойным переводам строки.
        """
        blocks = []
        if "|" in text:
            parts = [part.strip() for part in text.split("|") if part.strip()]
            for part in parts:
                blocks.extend([subblock.strip() for subblock in re.split(r'\n\s*\n', part) if subblock.strip()])
        else:
            blocks = [block.strip() for block in re.split(r'\n\s*\n', text) if block.strip()]
        return blocks

    @classmethod
    def process_block(cls, block: str) -> Dict[str, str]:
        """
        Обрабатывает блок текста, извлекая текстовую и изображенческую составляющие.
        Если в блоке присутствует URL изображения, извлекается первый найденный, а затем удаляется из текста.
        Также удаляются все конструкции markdown-изображений.
        """
        raw_lines = block.splitlines()
        filtered_lines = [line for line in raw_lines if line.strip() not in {"'", '""'}]
        url = ""
        processed_lines = []
        for line in filtered_lines:
            candidate = cls.extract_image_url_from_line(line)
            if candidate and not url:
                url = candidate
                line = line.replace(candidate, "")
            processed_lines.append(line)
        # Удаляем все конструкции markdown-изображений (в том числе с заполненными URL)
        joined = "\n".join(processed_lines)
        joined = re.sub(r'!\[.*?\]\(.*?\)', '', joined)
        text_cleaned = cls.clean_text(joined)
        return {"text_response": text_cleaned, "image_response": url}

    @classmethod
    def extract_entry(cls, entry: str) -> List[Dict[str, str]]:
        """
        Если в блоке присутствует символ '|', разделяет его на части и обрабатывает каждую,
        иначе обрабатывает весь блок.
        """
        if "|" in entry:
            parts = [part.strip() for part in entry.split("|") if part.strip()]
            return [cls.process_block(part) for part in parts]
        return [cls.process_block(entry)]

    @classmethod
    def process_and_split_bouquet_response(cls, assistant_response: str, max_length: int = 999) -> List[Dict[str, str]]:
        """
        Обрабатывает ответ ассистента, разбивая его на текстовые и изображенческие части.
        Сначала текст делится на блоки по символу '|' и двойным переводам строки, затем каждый блок обрабатывается.
        Если текст блока превышает max_length, он дополнительно разбивается.
        """
        if not assistant_response:
            logging.error("Пустой assistant_response")
            return []
        blocks = cls.split_into_blocks(assistant_response)
        result: List[Dict[str, str]] = []
        for block in blocks:
            msg = cls.process_block(block)
            text_entry = msg["text_response"]
            image_entry = msg["image_response"]
            if len(text_entry) > max_length:
                parts = textwrap.wrap(text_entry, width=max_length, break_long_words=False, break_on_hyphens=False)
                for part in parts:
                    if part.strip() or image_entry.strip():
                        result.append({
                            "text_response": part,
                            "image_response": image_entry
                        })
            elif text_entry.strip() or image_entry.strip():
                result.append({
                    "text_response": text_entry,
                    "image_response": image_entry
                })
        return result

text_processor = AIResponseFormatter()















# import re
# import logging
# import textwrap
# from typing import List, Dict, Optional

# class AIResponseFormatter:
#     # Глобально скомпилированный паттерн для поиска URL изображений
#     IMAGE_URL_PATTERN = re.compile(r'https?://\S+\.(?:jpg|jpeg|png|gif|bmp|webp)', re.IGNORECASE)
    
#     # Паттерн для удаления лишних символов форматирования
#     CLEAN_PATTERN = re.compile(r'(\*\*|\*|\'|"|\|)')

#     @classmethod
#     def clean_text(cls, text: Optional[str]) -> str:
#         """
#         Очищает текст от лишних символов форматирования, сводит несколько пробелов к одному
#         и несколько пустых строк к одной. Если текст оканчивается двоеточием, оно удаляется.
#         """
#         if not text:
#             return ""
#         # Удаляем лишние символы с помощью регулярного выражения
#         text = cls.CLEAN_PATTERN.sub('', text)
#         # Сводим несколько пробелов к одному (оставляем только пробелы, чтобы не затронуть переводы строк)
#         text = re.sub(r' {2,}', ' ', text)
#         # Сводим несколько пустых строк к одной
#         text = re.sub(r'\n\s*\n+', "\n\n", text)
#         text = text.strip()
#         # Если текст заканчивается двоеточием, удаляем его
#         if text.endswith(":"):
#             text = text[:-1].strip()
#         return text

#     @classmethod
#     def extract_image_url_from_line(cls, line: str) -> Optional[str]:
#         """
#         Извлекает URL изображения из строки, если он присутствует.
#         """
#         match = cls.IMAGE_URL_PATTERN.search(line)
#         if match:
#             return match.group(0).strip()
#         return None

#     @staticmethod
#     def split_into_blocks(text: str) -> List[str]:
#         """
#         Разбивает текст на блоки.
#         Если присутствует символ '|', сначала разбиваем по нему, затем каждый блок дополнительно
#         разделяем по двойным переводам строки. Если разделителя '|' нет, просто разбиваем по двойным
#         переводам строки.
#         """
#         blocks = []
#         if "|" in text:
#             parts = [part.strip() for part in text.split("|") if part.strip()]
#             for part in parts:
#                 blocks.extend([subblock.strip() for subblock in re.split(r'\n\s*\n', part) if subblock.strip()])
#         else:
#             blocks = [block.strip() for block in re.split(r'\n\s*\n', text) if block.strip()]
#         return blocks

#     @classmethod
#     def process_block(cls, block: str) -> Dict[str, str]:
#         """
#         Обрабатывает блок текста, извлекая текстовую и изображенческую составляющие.
#         Если в блоке присутствует URL изображения, он извлекается (первый найденный) и удаляется из текста.
#         """
#         # Разбиваем блок на строки, исключая строки, состоящие только из кавычек.
#         raw_lines = block.splitlines()
#         filtered_lines = [line for line in raw_lines if line.strip() not in {"'", '""'}]
#         url = ""
#         processed_lines = []
#         for line in filtered_lines:
#             candidate = cls.extract_image_url_from_line(line)
#             if candidate and not url:
#                 url = candidate
#                 line = line.replace(candidate, "")
#             processed_lines.append(line)

#         # Фильтруем строки, которые состоят только из markdown-изображения, учитывая наличие alt-текста и URL в скобках.
#         processed_lines = [
#             line for line in processed_lines
#             if not re.match(r'^\s*!\[.*?\]\(.*?\)\s*$', line)
#         ]
        
#         # Объединяем строки с сохранением переносов и очищаем текст
#         text_cleaned = cls.clean_text("\n".join(processed_lines))
#         return {"text_response": text_cleaned, "image_response": url}

#     @classmethod
#     def extract_entry(cls, entry: str) -> List[Dict[str, str]]:
#         """
#         Если в блоке присутствует символ '|', разделяет его на части и обрабатывает каждую часть,
#         иначе обрабатывает весь блок.
#         """
#         if "|" in entry:
#             parts = [part.strip() for part in entry.split("|") if part.strip()]
#             return [cls.process_block(part) for part in parts]
#         return [cls.process_block(entry)]

#     @classmethod
#     def process_and_split_bouquet_response(cls, assistant_response: str, max_length: int = 999) -> List[Dict[str, str]]:
#         """
#         Обрабатывает и разделяет ответ ассистента на текстовые и изображенческие части.
#         Сначала текст разбивается на блоки по символу '|' и двойным переводам строки,
#         затем каждый блок обрабатывается отдельно. Если текст блока превышает max_length,
#         он разбивается на части с сохранением целостности слов.
#         """
#         if not assistant_response:
#             logging.error("Пустой assistant_response")
#             return []
        
#         blocks = cls.split_into_blocks(assistant_response)
#         result: List[Dict[str, str]] = []
#         for block in blocks:
#             msg = cls.process_block(block)
#             text_entry = msg["text_response"]
#             image_entry = msg["image_response"]

#             if len(text_entry) > max_length:
#                 parts = textwrap.wrap(text_entry, width=max_length, break_long_words=False, break_on_hyphens=False)
#                 for part in parts:
#                     if part.strip() or image_entry.strip():
#                         result.append({
#                             "text_response": part,
#                             "image_response": image_entry
#                         })
#             elif text_entry.strip() or image_entry.strip():
#                 result.append({
#                     "text_response": text_entry,
#                     "image_response": image_entry
#                 })

#         return result

# text_processor = AIResponseFormatter()