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



import unittest

class TestAIResponseFormatter(unittest.TestCase):
    def setUp(self):
        self.formatter = AIResponseFormatter()

    def test_clean_text(self):
        input_text = "  **Hello**   World  \n\n\n   :"
        expected = "Hello World"
        self.assertEqual(self.formatter.clean_text(input_text), expected)

    def test_extract_image_url_from_line(self):
        line = "![Image](https://example.com/test.jpg)"
        expected = "https://example.com/test.jpg"
        self.assertEqual(self.formatter.extract_image_url_from_line(line), expected)

    def test_split_into_blocks_without_separator(self):
        text = "Block1\n\nBlock2"
        expected = ["Block1", "Block2"]
        self.assertEqual(self.formatter.split_into_blocks(text), expected)

    def test_split_into_blocks_with_separator(self):
        text = "Block1|Block2"
        expected = ["Block1", "Block2"]
        self.assertEqual(self.formatter.split_into_blocks(text), expected)

    def test_process_block(self):
        block = (
            "1. **Букет \"Pink Mondial\" (25)**\n"
            "Стоимость: **18 500 тенге**\n"
            "![Pink Mondial](https://example.com/image1.jpg)"
        )
        result = self.formatter.process_block(block)
        self.assertNotIn("![Pink Mondial]", result["text_response"])
        self.assertEqual(result["image_response"], "https://example.com/image1.jpg")
        self.assertIn("Букет Pink Mondial", result["text_response"])
        self.assertIn("18 500 тенге", result["text_response"])

    def test_extract_entry(self):
        entry = "Простой тестовый блок"
        result = self.formatter.extract_entry(entry)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["text_response"], "Простой тестовый блок")

    def test_process_and_split_bouquet_response(self):
        assistant_response = (
            "Вот несколько готовых букетов на витрине:\n\n"
            "1. **Букет \"Pink Mondial\" (25)**\n"
            "   Стоимость: **18 500 тенге**\n"
            "   ![Pink Mondial](https://example.com/image1.jpg)\n\n"
            "2. **Букет \"Коробки 21/21\" (Pink Floyd)**\n"
            "   Стоимость: **14 900 тенге**\n"
            "   ![Коробки 21/21](https://example.com/image2.jpg)\n\n"
            "3. **Букет \"Country Blues\" (15)**\n"
            "   Стоимость: **13 000 тенге**\n"
            "   ![Country Blues](https://example.com/image3.jpg)\n\n"
            "Какой из этих вариантов вам интересен? Если хотите, можем предложить ещё варианты! 😊"
        )
        results = self.formatter.process_and_split_bouquet_response(assistant_response)
        self.assertTrue(len(results) > 0)
        for res in results:
            self.assertNotRegex(res["text_response"], r'!\[.*?\]\(.*?\)')
            if res["image_response"]:
                self.assertTrue(res["image_response"].startswith("https://"))

    def test_markdown_link_conversion(self):
        input_text = "Проверьте наш Instagram: [https://www.instagram.com/for.you.flowers.kz](https://www.instagram.com/for.you.flowers.kz)."
        expected = "Проверьте наш Instagram: https://www.instagram.com/for.you.flowers.kz."
        self.assertEqual(self.formatter.clean_text(input_text), expected)

    def test_multiple_links_conversion(self):
        input_text = (
            "Наша страница: [ https://www.instagram.com/for.you.flowers.kz ]( https://www.instagram.com/for.you.flowers.kz ) и "
            "наш сайт: [https://example.com](https://example.com). А вот ссылка с другим текстом: [сайт](https://different.com)."
        )
        expected = (
            "Наша страница: https://www.instagram.com/for.you.flowers.kz и наш сайт: https://example.com. А вот ссылка с другим текстом: [сайт](https://different.com)."
        )
        self.assertEqual(self.formatter.clean_text(input_text), expected)

    def test_process_block_with_markdown_link(self):
        block = "Посмотрите наш Instagram: [https://www.instagram.com/for.you.flowers.kz](https://www.instagram.com/for.you.flowers.kz)"
        result = self.formatter.process_block(block)
        self.assertNotIn("[https://www.instagram.com/for.you.flowers.kz]", result["text_response"])
        self.assertIn("https://www.instagram.com/for.you.flowers.kz", result["text_response"])

    # Дополнительные тесты с максимально непредсказуемыми данными

    def test_unpredictable_clean_text(self):
        input_text = "  \t**Hello**\n\n\nWorld\t\t  **Test**  :  \n\nRandom   Spaces  "
        expected = "Hello\n\nWorld Test Random Spaces"
        self.assertEqual(self.formatter.clean_text(input_text), expected)

    def test_unpredictable_markdown_links(self):
        input_text = (
            "Ссылка1: [ https://site1.com ]( https://site1.com ) и "
            "Ссылка2: [https://site2.com](https://site2.com) и "
            "Ссылка3: [Site3](https://site3.com) и "
            "Ссылка4: [https://site4.com](https://site4.com)!"
        )
        expected = (
            "Ссылка1: https://site1.com и Ссылка2: https://site2.com и Ссылка3: [Site3](https://site3.com) и Ссылка4: https://site4.com!"
        )
        self.assertEqual(self.formatter.clean_text(input_text), expected)

    def test_random_unpredictable_input(self):
        input_text = "Lorem ipsum dolor sit amet, consectetur  \t adipiscing elit. \n\nSed do eiusmod tempor incididunt ut labore et dolore magna aliqua."
        expected = "Lorem ipsum dolor sit amet, consectetur adipiscing elit.\n\nSed do eiusmod tempor incididunt ut labore et dolore magna aliqua."
        self.assertEqual(self.formatter.clean_text(input_text), expected)

    def test_process_block_with_multiple_images_and_links(self):
        block = (
            "Check this out: ![Image1](https://example.com/image1.jpg)\n"
            "А также наш Instagram: [https://www.instagram.com/for.you.flowers.kz](https://www.instagram.com/for.you.flowers.kz)\n"
            "Еще одна картинка: ![Image2](https://example.com/image2.png)"
        )
        result = self.formatter.process_block(block)
        self.assertEqual(result["image_response"], "https://example.com/image1.jpg")
        self.assertIn("https://www.instagram.com/for.you.flowers.kz", result["text_response"])
        self.assertNotRegex(result["text_response"], r'!\[.*?\]\(.*?\)')

    def test_split_into_blocks_complex(self):
        input_text = "Block1\n\nBlock2|Block3\n\nBlock4|Block5|Block6\n\nBlock7"
        expected = ["Block1", "Block2", "Block3", "Block4", "Block5", "Block6", "Block7"]
        self.assertEqual(self.formatter.split_into_blocks(input_text), expected)

    def test_process_and_split_bouquet_response_unpredictable(self):
        assistant_response = (
            "Random text part 1 with link [https://randomsite.com](https://randomsite.com) and image ![Img](https://example.com/img1.jpg)\n\n"
            "||\n\n"
            "Random text part 2 with extra    spaces and newline\n\n"
            "More text with [https://anotherlink.com](https://anotherlink.com) and image ![Img2](https://example.com/img2.png)\n\n"
            "End part with no extra stuff."
        )
        results = self.formatter.process_and_split_bouquet_response(assistant_response)
        found_link = any("https://randomsite.com" in res["text_response"] for res in results)
        found_second_link = any("https://anotherlink.com" in res["text_response"] for res in results)
        found_img = any(
            res["image_response"] in ("https://example.com/img1.jpg", "https://example.com/img2.png")
            for res in results
        )
        self.assertTrue(found_link)
        self.assertTrue(found_second_link)
        self.assertTrue(found_img)
        for res in results:
            self.assertNotRegex(res["text_response"], r'!\[.*?\]\(.*?\)')


    def test_variant_1(self):
        raw_variant_1 = (
            "Извините, пожалуйста, я пока не умею отправлять фотографии. | "
            "Но вы можете посмотреть наши букеты и композиции в нашем Instagram: [https://www.instagram.com/for.you.flowers.kz](https://www.instagram.com/for.you.flowers.kz). | "
            "Напишите мне название понравившегося вам букета, и я оформлю заказ! 😊"
        )
        expected_variant_1 = [
            {
                "text_response": "Извините, пожалуйста, я пока не умею отправлять фотографии.",
                "image_response": ""
            },
            {
                "text_response": "Но вы можете посмотреть наши букеты и композиции в нашем Instagram: https://www.instagram.com/for.you.flowers.kz.",
                "image_response": ""
            },
            {
                "text_response": "Напишите мне название понравившегося вам букета, и я оформлю заказ! 😊",
                "image_response": ""
            }
        ]
        result = self.formatter.extract_entry(raw_variant_1)
        self.assertEqual(result, expected_variant_1)

    def test_variant_2(self):
        raw_variant_2 = (
            "Вот несколько вариантов букетов с розами, которые мы можем предложить:\n\n"
            "1. **Букет \"ДНК страсти в переноске\"**  \n"
            "   Состав: \n"
            "   - Джульетта кустовая - 8 шт. \n"
            "   - Гортензия - 3 шт.\n"
            "   - Переходник - 1 шт.  \n"
            "   Стоимость: 27 500 тенге  \n"
            "   ![ДНК страсти в переноске](https://e921-93-157-179-48.ngrok-free.app/images/bouquets_recipes_images/DNK-strasti-v-perenoske_0442ef1d-4059-4e05-a904-8099665d4576_c6ace7b8-f440-4074-b88c-209f6dbe54da.jpg)\n\n"
            "2. **Букет \"Кубки\"** \n"
            "   Стоимость: от 31 300 до 44 400 тенге (в зависимости от варианта).  \n"
            "   Состав варианта: \n"
            "   - Розы - 3 шт.\n"
            "   - Гортензия - 2 шт.  \n"
            "   ![Кубки](https://e921-93-157-179-48.ngrok-free.app/images/bouquets_recipes_images/kubki.jpg) \n\n"
            "3. **Букет \"Сладости\"** \n"
            "   Минимальная цена: 10 000 тенге.  \n"
            "   Состав варианта: \n"
            "   - Розы - 5 шт.\n"
            "   - Гортензия - 2 шт.  \n"
            "   ![Сладости](https://e921-93-157-179-48.ngrok-free.app/images/bouquets_recipes_images/sladosti.jpg) \n\n"
            "Если какой-то вариант вас заинтересовал, сообщите, и я дам дополнительные детали! 😊"
        )
        expected_variant_2 = [
            {
                "text_response": "Вот несколько вариантов букетов с розами, которые мы можем предложить:",
                "image_response": ""
            },
            {
                "text_response": "1. Букет ДНК страсти в переноске \n Состав: \n - Джульетта кустовая - 8 шт. \n - Гортензия - 3 шт.\n - Переходник - 1 шт. \n Стоимость: 27 500 тенге",
                "image_response": "https://e921-93-157-179-48.ngrok-free.app/images/bouquets_recipes_images/DNK-strasti-v-perenoske_0442ef1d-4059-4e05-a904-8099665d4576_c6ace7b8-f440-4074-b88c-209f6dbe54da.jpg"
            },
            {
                "text_response": "2. Букет Кубки \n Стоимость: от 31 300 до 44 400 тенге (в зависимости от варианта). \n Состав варианта: \n - Розы - 3 шт.\n - Гортензия - 2 шт.",
                "image_response": "https://e921-93-157-179-48.ngrok-free.app/images/bouquets_recipes_images/kubki.jpg"
            },
            {
                "text_response": "3. Букет Сладости \n Минимальная цена: 10 000 тенге. \n Состав варианта: \n - Розы - 5 шт.\n - Гортензия - 2 шт.",
                "image_response": "https://e921-93-157-179-48.ngrok-free.app/images/bouquets_recipes_images/sladosti.jpg"
            },
            {
                "text_response": "Если какой-то вариант вас заинтересовал, сообщите, и я дам дополнительные детали! 😊",
                "image_response": ""
            }
        ]
        result = self.formatter.process_and_split_bouquet_response(raw_variant_2)
        self.assertEqual(result, expected_variant_2)

if __name__ == "__main__":
    unittest.main()
