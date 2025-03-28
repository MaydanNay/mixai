import re
import logging
import textwrap
from typing import List, Dict, Optional

class AIResponseHandler:
    # Паттерн для поиска URL изображений и удаления лишних символов форматирования
    IMAGE_URL_PATTERN = re.compile(r'https?://\S+\.(?:jpg|jpeg|png|gif|bmp|webp)', re.IGNORECASE)
    CLEAN_PATTERN = re.compile(r'(\*\*|\*|\'|"|\|)')

    @classmethod
    def clean_text(cls, text: Optional[str]) -> str:
        """
        Обработка и очистка текста от лишних символов.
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

        # Объединяем абзацы через два перевода строки
        result = "\n\n".join(paragraphs)

        # Преобразуем markdown-ссылки вида [ URL ]( URL ) в простой URL.
        # Изменили шаблон: убрали ленивый квантификатор +? на +, чтобы корректно захватывать всю строку URL.
        def replace_markdown_link(match):
            return match.group("url").strip()
        result = re.sub(r'\[\s*(?P<url>https?://[^\]]+)\s*\]\(\s*(?P=url)\s*\)', replace_markdown_link, result)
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

assistant_response_handler = AIResponseHandler()

import unittest
import textwrap

class TestAIResponseHandler(unittest.TestCase):
    def test_empty_response(self):
        """Проверяем обработку пустого ответа: функция должна вернуть пустой список."""
        result = AIResponseHandler.process_and_split_bouquet_response("")
        self.assertEqual(result, [])
    
    def test_single_block_with_image(self):
        """
        Тестируем один блок, где неожиданно сочетаются эпичные образы и URL изображения.
        История о портале в параллельную реальность, где единороги танцуют самбу, становится ярким примером.
        """
        input_text = ("Начало великого путешествия: портал, ведущий в мир, где единороги танцуют самбу под звездами, "
                      "раскрывает тайны вселенной. http://example.com/mystery.jpg")
        result = AIResponseHandler.process_and_split_bouquet_response(input_text)
        self.assertEqual(len(result), 1)
        # Проверяем, что URL удален из текстовой части
        self.assertNotIn("http://example.com/mystery.jpg", result[0]["text_response"])
        # URL изображения должен быть извлечен
        self.assertEqual(result[0]["image_response"], "http://example.com/mystery.jpg")
        self.assertEqual(result[0]["text_response"],
                         "Начало великого путешествия: портал, ведущий в мир, где единороги танцуют самбу под звездами, раскрывает тайны вселенной.")

    def test_multiple_blocks_with_pipe_separator(self):
        """
        Тестируем разделение на блоки с использованием символа '|'. 
        Первый блок — это мистический лес, где деревья разговаривают с луной, а второй — затонувший корабль с призрачными пиратами.
        """
        input_text = (
            "Первый блок: в сердце леса, где деревья шепчут секреты луны и раскрывают древние тайны, "
            "появляется мифический образ. http://example.com/forest.png | "
            "Второй блок: затонувший корабль, окутанный мистическим туманом, где эхо пиратских легенд оживает."
        )
        result = AIResponseHandler.process_and_split_bouquet_response(input_text)
        self.assertEqual(len(result), 2)
        # Проверяем первый блок
        self.assertNotIn("http://example.com/forest.png", result[0]["text_response"])
        self.assertEqual(result[0]["image_response"], "http://example.com/forest.png")
        self.assertEqual(result[0]["text_response"],
                         "Первый блок: в сердце леса, где деревья шепчут секреты луны и раскрывают древние тайны, появляется мифический образ.")
        # Проверяем второй блок
        self.assertEqual(result[1]["image_response"], "")
        self.assertEqual(result[1]["text_response"],
                         "Второй блок: затонувший корабль, окутанный мистическим туманом, где эхо пиратских легенд оживает.")

    def test_text_splitting_over_max_length(self):
        """
        Проверяем, что текст, превышающий заданный максимальный размер, разбивается на части.
        Здесь эпическая история о космосе повторяется многократно, превращаясь в калейдоскоп строк, каждая из которых не превышает max_length.
        """
        long_text = ("Великие тайны вселенной открываются перед взором каждого путника, " * 10).strip()
        input_text = f"{long_text} http://example.com/space.jpg"
        max_length = 50  # Задаем короткий лимит для принудительного разбиения
        result = AIResponseHandler.process_and_split_bouquet_response(input_text, max_length=max_length)
        # Каждая часть не должна превышать max_length и при этом должна сохранять привязанный URL
        for block in result:
            self.assertTrue(len(block["text_response"]) <= max_length)
            self.assertEqual(block["image_response"], "http://example.com/space.jpg")
    
    def test_markdown_link_conversion(self):
        """
        Проверяем преобразование markdown-ссылок в обычные URL.
        В этом сюрреалистическом тексте волшебный лес манит к себе, а ссылка, оформленная в markdown,
        должна остаться в тексте, но не быть извлеченной как изображение.
        """
        input_text = ("Волшебный лес манит: [ http://example.com/magic.png ]( http://example.com/magic.png ) "
                      "и дарует силу мечтаний, преображая миры.")
        result = AIResponseHandler.process_and_split_bouquet_response(input_text)
        self.assertIn("http://example.com/magic.png", result[0]["text_response"])
        self.assertEqual(result[0]["image_response"], "")
    
    def test_unexpected_large_text(self):
        """
        Тестируем обработку максимально неожиданного и гигантского текста,
        где абсурд и сюрреализм переплетаются в поэтическом потоке сознания:
        
        "В зените абсурда, когда дождь льет лимонад, а время становится эластичным, 
        где небеса рассыпаются, как лепестки забытых роз, и каждый звук — симфония вселенной, 
        рассказывающей о параллельных мирах и бесконечных возможностях человеческой души. 
        Сквозь лабиринт мыслей и мечтаний, подобно сияющему метеору, прорывается истина, 
        обещающая переворот в мире привычного и предсказуемого."
        
        URL изображения должен быть извлечен, а текст — очищен от него.
        """
        input_text = (
            "В зените абсурда, когда дождь льет лимонад, а время становится эластичным, "
            "где небеса рассыпаются, как лепестки забытых роз, и каждый звук — симфония вселенной, "
            "рассказывающей о параллельных мирах и бесконечных возможностях человеческой души. "
            "Сквозь лабиринт мыслей и мечтаний, подобно сияющему метеору, прорывается истина, "
            "обещающая переворот в мире привычного и предсказуемого. "
            "http://example.com/surreal.jpg"
        )
        result = AIResponseHandler.process_and_split_bouquet_response(input_text)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["image_response"], "http://example.com/surreal.jpg")
        expected_text = (
            "В зените абсурда, когда дождь льет лимонад, а время становится эластичным, "
            "где небеса рассыпаются, как лепестки забытых роз, и каждый звук — симфония вселенной, "
            "рассказывающей о параллельных мирах и бесконечных возможностях человеческой души. "
            "Сквозь лабиринт мыслей и мечтаний, подобно сияющему метеору, прорывается истина, "
            "обещающая переворот в мире привычного и предсказуемого."
        )
        self.assertEqual(result[0]["text_response"], expected_text)

if __name__ == '__main__':
    unittest.main()
