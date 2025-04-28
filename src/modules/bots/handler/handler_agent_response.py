import re
import logging
import textwrap
from typing import List, Dict, Optional

class AIResponseHandler:
    # Паттерн для поиска URL изображений и удаления лишних символов форматирования
    IMAGE_URL_PATTERN = re.compile(r'https?://\S+\.(?:jpg|jpeg|png|gif|bmp|webp)', re.IGNORECASE)
    CLEAN_PATTERN = re.compile(r'(\*\*|\*|\'|"|\|)')

    # Обработка и очистка текста от лишних символов
    @classmethod
    def clean_text(cls, text: Optional[str]) -> str:
        if not text:
            return ""
        
        # Заменяем символ «—» на стандартный дефис «-»
        text = text.replace("—", "-")

        # Заменяем табуляции на пробелы
        text = text.replace("\t", " ")

        # Удаляем символы форматирования
        text = cls.CLEAN_PATTERN.sub('', text)

        # Сводим несколько пробелов к одному
        text = re.sub(r' +', ' ', text)
        text = text.strip()

        # Разбиваем на абзацы (по одному или более пустым строкам)
        paragraphs = re.split(r'\n\s*\n+', text)
        paragraphs = [p.strip() for p in paragraphs if p.strip()]

        # Объединяем абзацы через два перевода строки
        result = "\n\n".join(paragraphs)

        # Преобразуем markdown-ссылки вида [ URL ]( URL ) в простой URL.
        def replace_markdown_link(match):
            return match.group("url").strip()
        result = re.sub(r'\[\s*(?P<url>https?://[^\]]+?)\s*\]\(\s*(?P=url)\s*\)', replace_markdown_link, result)
        
        return result


    # Извлекает URL изображения из строки, если он присутствует
    @classmethod
    def extract_image_url_from_line(cls, line: str) -> Optional[str]:
        match = cls.IMAGE_URL_PATTERN.search(line)
        if match:
            return match.group(0).strip()
        
        return None

    # # Разбивает текст на блоки с помощью |
    # @staticmethod
    # def split_into_blocks(text: str) -> List[str]:
    #     blocks = []
    #     if "|" in text:
    #         parts = [part.strip() for part in text.split("|") if part.strip()]
    #         for part in parts:
    #             blocks.extend([subblock.strip() for subblock in re.split(r'\n\s*\n', part) if subblock.strip()])
    #     else:
    #         blocks = [block.strip() for block in re.split(r'\n\s*\n', text) if block.strip()]
        
    #     return blocks

    @staticmethod
    def split_into_blocks(text: str) -> List[str]:
        # 1) По двойным переносам строк
        paras = [p.strip() for p in re.split(r'\n{2,}', text) if p.strip()]
        blocks = []
        for para in paras:
            # 2) По предложениям
            # sentences = re.split(r'(?<=[.!?]) +', para)
            sentences = re.split(r'(?<=[.!?])\s+', para)
            blocks.extend([s.strip() for s in sentences if s.strip()])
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

        # Если в конце текста остаётся избыточный дефис ('-'), удаляем его
        text_cleaned = re.sub(r'\n\s*-\s*$', '', text_cleaned)
        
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

    # @classmethod
    # def process_and_split_block_response(cls, assistant_response: str, max_length: int = 999) -> List[Dict[str, str]]:
    #     """
    #     Обрабатывает ответ ассистента, разбивая его на текстовые и изображенческие части.
    #     Сначала текст делится на блоки по символу '|' и двойным переводам строки, затем каждый блок обрабатывается.
    #     Если текст блока превышает max_length, он дополнительно разбивается.
    #     """
    #     if not assistant_response:
    #         logging.error("Пустой assistant_response")
    #         return []

    #     result: List[Dict[str, str]] = []
    #     blocks = cls.split_into_blocks(assistant_response)
    #     for block in blocks:
    #         msg = cls.process_block(block)
    #         text_entry = msg["text_response"]
    #         image_entry = msg["image_response"]
    #         if len(text_entry) > max_length:
    #             parts = textwrap.wrap(text_entry, width=max_length, break_long_words=False, break_on_hyphens=False)
    #             for part in parts:
    #                 if part.strip() or image_entry.strip():
    #                     result.append({
    #                         "text_response": part,
    #                         "image_response": image_entry
    #                     })
    #         elif text_entry.strip() or image_entry.strip():
    #             result.append({
    #                 "text_response": text_entry,
    #                 "image_response": image_entry
    #             })

    #     # Объединяем последовательные блоки
    #     merged_result: List[Dict[str, str]] = []
    #     for msg in result:
    #         if not msg["text_response"].strip() and msg["image_response"].strip():
    #             if merged_result:
    #                 # Если у предыдущего блока ещё не было прикрепленного изображения, добавляем
    #                 if not merged_result[-1]["image_response"].strip():
    #                     merged_result[-1]["image_response"] = msg["image_response"]
    #                 else:
    #                     # Если уже есть изображение, то просто добавляем пробел
    #                     merged_result[-1]["image_response"] += " " + msg["image_response"]
    #             else:
    #                 # Если это первый блок – оставляем как есть
    #                 merged_result.append(msg)
    #         else:
    #             merged_result.append(msg)
                
    #     return merged_result

    @classmethod
    def process_and_split_block_response(cls, assistant_response: str, max_length: int = 999):

        blocks = cls.split_into_blocks(assistant_response)
        logging.debug(f"[AIResponseHandler] split into {len(blocks)} blocks")

        result = []
        for block in blocks:
            # дальше ваш прежний process_block
            msg = cls.process_block(block)
            text = msg["text_response"]
            if len(text) > max_length:
                parts = textwrap.wrap(text, width=max_length, break_long_words=False)
                for part in parts:
                    result.append({"text_response": part, "image_response": msg["image_response"]})
            else:
                result.append(msg)
        return result
    
assistant_response_handler = AIResponseHandler()