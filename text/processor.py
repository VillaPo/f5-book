import os
import re
from text.russian import normalize_all as normalize_russian
from ruaccent import RUAccent
from tqdm import tqdm

class TextProcessor:
    def __init__(self, log_dir: str = "/home/alexpo/tts_ru/f5-book/logs"):
        """
        Инициализирует TextProcessor с Accentizer.
        """
        my_dict = {
                    "какая": "как+ая",
                    "должно": "должн+о",
                    "тонущий": "т+онущий",
                    "тонущая": "т+онущая",
                    "воротами": "вор+отами",
                    "небо": "н+ебо",
                    "неба": "н+еба",
                    "небу": "н+ебу",
                    "небе": "н+ебе",
                    "небом": "н+ебом",
                    "лев": "л+ев",
                    "пита": "п+ита",
                    "питу": "п+иту",
                    "питом": "п+итом",
                    "раза" : "р+аза",
                    "морган" : "м+орган",  
                    "моргана" : "м+органа",
                    "моргану" : "м+органу",
                    "морганом" : "м+органом",
                    "моргане" : "м+органе",
                    "инфопочка" : "инфоп+очка",
                    "инфопочки" : "инфоп+очки",
                    "инфопочке" : "инфоп+очке",
                    "инфопочкой" : "инфоп+очкой",
                    "инфопочках" : "инфоп+очках",
                    "инфопочку" : "инфоп+очку",
                    "инфопочками" : "инфоп+очками",
                    "широко": "широк+о",
                    "компани": "к+омпани",
                    "кампани": "к+ампани",
                    "Швамбрания": "Швамбр+ания",
                    "Швамбрании": "Швамбр+ании",
                    "Швамбранию": "Швамбр+анию",
                    "Швамбранией": "Швамбр+анией"
        }

        model_size = "big_poetry" # or "turbo3.1"
        work_dir='/home/alexpo/tts_ru/f5-book/checkpoints/ruaccent'

        self.accentizer = RUAccent()
        self.accentizer.load(omograph_model_size=model_size, 
                             use_dictionary=True, 
                             custom_dict=my_dict,
                             tiny_mode=False, 
                             workdir=work_dir, 
                             device='cuda' # !set to 'cuda' if you have onnxruntime-gpu and cudnn installed, default is 'cpu'!
        )
        
        self.log_dir = log_dir

    def split_segments(self, normalized_text: str, max_length: int) -> list[str]:
        """
        Разбивает текст на сегменты заданной максимальной длины.
        Args:
            text (str): Исходный текст.
            max_length (int): Максимальная длина сегмента.

        Returns:
            list[str]: Список сегментов текста.
        """
        SENTENCE_ENDS = ".!?…"
        PUNCTUATION = ",;:—" 
        WHITESPACE = " \t\n\r"
        BREAK_CHARS = SENTENCE_ENDS + PUNCTUATION + WHITESPACE

        split_segments = []
        start = 0
        while start < len(normalized_text):
            # Where we wish to end the segment
            end = min(start + max_length, len(normalized_text))

            # If the remaining part of the text is shorter or equal max_length, we take it all
            if len(normalized_text) - start <= max_length:
                chunk = normalized_text[start:]
                if chunk.strip():
                    split_segments.append(chunk.strip())
                break

            # Find the best occurrence of a break character within the segment, while moving backwards
            split_pos = -1

            # At first, we try to find a sentence end
            for char in SENTENCE_ENDS:
                pos = normalized_text.rfind(char, start, end)
                if pos > split_pos:
                    split_pos = pos

            # If a sentence end was found, we'll break just after it
            if split_pos != -1:
                split_pos += 1
            else:
                # Look for other punctuation and break after the last one
                for char in PUNCTUATION:
                    pos = normalized_text.rfind(char, start, end)
                    if pos > split_pos:
                        split_pos = pos
                if split_pos != -1:
                    split_pos += 1
                else:
                    # Look for whitespace to break on
                    pos = normalized_text.rfind(' ', start, end)
                    if pos != -1:
                        split_pos = pos + 1
                    else:
                        # Let's check the end of the segment is not in the middle of a word
                        if end < len(normalized_text) and normalized_text[end] not in BREAK_CHARS \
                        and normalized_text[end - 1] not in BREAK_CHARS:
                            print(f"  Warning: No suitable break found before index {end}. Looking forward...")
                            next_break_pos = -1
                            min_pos = len(normalized_text)
                            for char in BREAK_CHARS:
                                pos = normalized_text.find(char, end)
                                if pos != -1 and pos < min_pos:
                                    min_pos = pos
                            if min_pos != len(normalized_text):
                                next_break_pos = min_pos
                                print(f"  Found next break char '{normalized_text[next_break_pos]}' at index {next_break_pos}. Splitting after it.")
                                split_pos = next_break_pos + 1
                            else:
                                print(f"  Warning: No break found after index {end}. Forcing split at{end=}.")
                                split_pos = end
                        else:
                            # 'end' is on a word boundary, we can split here
                            split_pos = end
            # Safety catch for the case when split_pos didn't change
            if split_pos <= start:
                print(f"  Critical Warning: Split position {split_pos} did not advance from start {start}. Forcing split at {end} to avoid loop.")
                split_pos = end
                if split_pos <= start: # Empty segment check
                    print(f"  Error: Cannot advance split position. Breaking loop.")
                    break

            # Extract the segment and add it to the list
            chunk = normalized_text[start:split_pos]
            if chunk.strip():
                split_segments.append(chunk.strip())
            start = split_pos
        
        if not split_segments:
            print("  Warning: No segments were created. The input text might be empty or contains only whitespaces.")
            return []
        
        print(f"Total segments after splitting: {len(split_segments)}")

        processed_segments = []
        print("Applying accentizer...")
        for segment in tqdm(split_segments, desc="Processing segments"):
            processed_segment = self.accentizer.process_all(segment)
            # Maybe F5 TTS expects whitespace after the last non-space char in a chunk, so should we join them with a space?
            processed_segments.append(f"{processed_segment} ")
                
        # --- DEBUG: ---
        debug_file_path = os.path.join(self.log_dir, "debug_processed_segments.txt")
        try:
            print(f"DEBUG: Writing processed segments to {debug_file_path}...")
            with open(debug_file_path, 'w', encoding='utf-8') as debug_f:
                for i, seg in enumerate(processed_segments):
                    debug_f.write(f"--- Segment {i+1} ---\n")
                    debug_f.write(seg + "\n\n")
            print(f"DEBUG: Successfully wrote processed segments to {debug_file_path}")
        except Exception as e_debug:
            print(f"DEBUG: Error writing processed segments to file: {e_debug}")
        # --- END DEBUG ---

        return processed_segments
    
    def process_text(self, input_text: str, max_length: int = 150) -> list[str]:
        """
        Обрабатывает текст: нормализует, разбивает на сегменты и расставляет ударения.

        Args:
            input_text (str): Входной текст.
            max_length (int): Максимальная длина сегмента для разбиения.
        Returns:
            list[str]: Список обработанных сегментов текста с расставленными ударениями.
        """
        normalized_line = normalize_russian(input_text, numbers=True, dates=True, currency=True)
        return self.split_segments(normalized_line, max_length)


    def process_file(self, input_file_path: str, max_length: int = 140) -> list[str]:
        """
        Обрабатывает текстовый файл: нормализует, разбивает на сегменты и расставляет ударения.

        Args:
            input_file_path (str): Путь к входному текстовому файлу.
            max_length (int): Максимальная длина сегмента для разбиения.
        Returns:
            list[str]: Список обработанных сегментов текста с расставленными ударениями.
        """
        try:
            with open(input_file_path, 'r', encoding='utf-8') as f:
                full_text = f.read()
        except FileNotFoundError:
            print(f"Error reading or processing input file {input_file_path}")
            return []
       
        return self.process_text(full_text, max_length)
