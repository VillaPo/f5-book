import re

# Naive implementation 
# This module provides functions to normalize Russian text, including converting Latin script to Cyrillic,
# thouhgh it's naive but have alot of useful text cleaning functions.

# Updated mapping dictionary with common digraphs
cyrrilization_mapping_extended = {
    'a': 'а', 'b': 'б', 'c': 'c', 'd': 'д', 'e': 'е',
    'f': 'ф', 'g': 'г', 'h': 'х', 'i': 'и', 'j': 'дж',
    'k': 'к', 'l': 'л', 'm': 'м', 'н': 'н', 'o': 'о',
    'p': 'п', 'q': 'к', 'r': 'р', 's': 'с', 't': 'т',
    'u': 'ю', 'v': 'в', 'w': 'в', 'x': 'кс', 'y': 'и',
    'z': 'з',
    # Common digraphs
    'sh': 'ш', 'ch': 'ч', 'th': 'з', 'ph': 'ф', 'oo': 'у', 'ee': 'и', 'kh': 'х', 'zh': 'ж', 'yo': 'ё', 'yu': 'ю', 
    'ya': 'я', 'ck': 'к', 'ng': 'н', 'ai': 'ай', 'ei': 'эй', 'ou': 'ау', 'au': 'ау', 'co': 'ко', 'qu': 'ку', 'ca': 'ка',
    # common trigraphs
    'sch': 'ск'
    # This map provides lowercase Cyrillic equivalents.
    # The cyrrilize_text function will handle case preservation.
}


# Russian letter to its phonetic pronunciation mapping
pronunciation_map = {
    'А': 'а', 'Б': 'бэ', 'В': 'вэ', 'Г': 'гэ', 'Д': 'дэ',
    'Е': 'е', 'Ё': 'ё', 'Ж': 'жэ', 'З': 'зэ', 'И': 'и',
    'Й': 'ий', 'К': 'ка', 'Л': 'эл', 'М': 'эм', 'Н': 'эн',
    'О': 'о', 'П': 'пэ', 'Р': 'эр', 'С': 'эс', 'Т': 'тэ',
    'У': 'у', 'Ф': 'эф', 'Х': 'ха', 'Ц': 'цэ', 'Ч': 'чэ',
    'Ш': 'ша', 'Щ': 'ща', 'Ъ': 'твёрдый знак', 'Ы': 'ы', 'Ь': 'мягкий знак',
    'Э': 'э', 'Ю': 'ю', 'Я': 'я'
}

# Function to expand abbreviations in the text
def expand_abbreviations(text):
    # Regex to find sequences of uppercase Cyrillic letters
    # Consider if we want to expand mixed-case like "СМИкс" -> "эс эм и ка эс"
    # For now, only full uppercase abbreviations
    abbreviations = re.findall(r'\b[А-ЯЁ][А-ЯЁ]+\b', text) # At least two uppercase letters

    # Expand each abbreviation using the pronunciation map
    for abbr in abbreviations:
        # Create a pronounced form of the abbreviation
        pronounced_parts = []
        for letter in abbr:
            pronounced_parts.append(pronunciation_map.get(letter, letter)) # Fallback to letter itself if not in map
        # Replace the abbreviation with its pronounced form
        text = text.replace(abbr, ' '.join(pronounced_parts))

    return text


def cyrrilize_text(text):
    """
    Convert a given text from Latin script to an approximate Cyrillic script,
    preserving case and handling common digraphs/trigraphs.

    The function attempts to match longer n-grams (like 'sch') before shorter ones.
    Case preservation rules:
    - If the Latin segment is all uppercase (e.g., "SCH"), the Cyrillic output is all uppercase (e.g., "СК").
    - If the Latin segment starts with an uppercase letter and is not all uppercase (e.g., "Sch"),
      the Cyrillic output starts with an uppercase letter, and the rest are lowercase (e.g., "Ск").
    - Otherwise (e.g., "sch", "sCh"), the Cyrillic output is all lowercase (e.g., "ск").
    Characters not found in the mapping are preserved as is.
    """
    cyrrilized_parts = []
    i = 0
    n = len(text)

    # Determine the unique lengths of keys in the mapping, sorted in descending order.
    # This ensures that longer n-grams (like "sch") are checked before shorter ones (like "ch" or "s").
    ngram_lengths_to_check = sorted(list(set(len(k) for k in cyrrilization_mapping_extended)), reverse=True)

    while i < n:
        matched_this_iteration = False
        for length in ngram_lengths_to_check:
            if i + length <= n:
                latin_segment = text[i : i + length]
                latin_segment_lower = latin_segment.lower()

                if latin_segment_lower in cyrrilization_mapping_extended:
                    cyr_replacement_lower = cyrrilization_mapping_extended[latin_segment_lower]

                    # Apply case preservation rules
                    if latin_segment.isupper():
                        # All uppercase Latin -> all uppercase Cyrillic
                        cyrrilized_parts.append(cyr_replacement_lower.upper())
                    elif latin_segment[0].isupper():
                        # Starts with uppercase Latin -> title case Cyrillic
                        cyrrilized_parts.append(cyr_replacement_lower[0].upper() + cyr_replacement_lower[1:])
                    else:
                        # All lowercase or mixed case not starting with upper -> all lowercase Cyrillic
                        cyrrilized_parts.append(cyr_replacement_lower)

                    i += length
                    matched_this_iteration = True
                    break  # Found the longest possible match starting at i

        if not matched_this_iteration:
            # No n-gram from the map matched, or it's a character not in the map (e.g., punctuation)
            # Append the original character and advance
            cyrrilized_parts.append(text[i])
            i += 1

    return "".join(cyrrilized_parts)

def number_to_words(n):
    """
    Convert a number into its word components in Russian
    """
    if n == 0:
        return 'ноль'

    units = ['','один','два','три','четыре','пять','шесть','семь','восемь','девять']
    teens = ['десять','одиннадцать','двенадцать','тринадцать','четырнадцать','пятнадцать','шестнадцать','семнадцать','восемнадцать','девятнадцать']
    tens = ['','десять','двадцать','тридцать','сорок','пятьдесят','шестьдесят','семьдесят','восемьдесят','девяносто']
    hundreds = ['','сто','двести','триста','четыреста','пятьсот','шестьсот','семьсот','восемьсот','девятьсот']
    
    thousand_units = ['тысяча', 'тысячи', 'тысяч']
    million_units = ['миллион', 'миллиона', 'миллионов']
    billion_units = ['миллиард', 'миллиарда', 'миллиардов']

    words = []

    # Helper function to resolve the correct form of thousands, millions, and billions
    def russian_plural(number, units):
        if number % 10 == 1 and number % 100 != 11:
            return units[0]
        elif 2 <= number % 10 <= 4 and (number % 100 < 10 or number % 100 >= 20):
            return units[1]
        else:
            return units[2]

    # Helper function to handle numbers below 1000
    def under_thousand(number):
        if number == 0:
            return []
        elif number < 10:
            return [units[number]]
        elif number < 20:
            return [teens[number - 10]]
        elif number < 100:
            return [tens[number // 10], units[number % 10]]
        else:
            return [hundreds[number // 100]] + under_thousand(number % 100)

    # Break the number into the billions, millions, thousands, and the rest
    billions = n // 1_000_000_000
    millions = (n % 1_000_000_000) // 1_000_000
    thousands = (n % 1_000_000) // 1_000
    remainder = n % 1_000

    if billions:
        words += under_thousand(billions) + [russian_plural(billions, billion_units)]
    if millions:
        words += under_thousand(millions) + [russian_plural(millions, million_units)]
    if thousands:
        # Special case for 'one' and 'two' in thousands
        if thousands % 10 == 1 and thousands % 100 != 11:
            pass  # Do not add "одна" for one thousand in spoken form
        elif thousands % 10 == 2 and thousands % 100 != 12:
            words.append('две')
        else:
            words += under_thousand(thousands)
        words.append(russian_plural(thousands, thousand_units))
    words += under_thousand(remainder)

    return ' '.join(word for word in words if word)


def detect_numbers(text):
    # Regular expression pattern for matching standalone numbers
    number_pattern = re.compile(r'\b\d+\b')
    # Find all matches and return them along with their start and end indices
    matches = list(number_pattern.finditer(text))
    number_matches = [{'number': match.group(), 'start': match.start(), 'end': match.end()} for match in matches]
    
    return number_matches

def number_to_words_digit_by_digit(n):
    """
    Convert a number into its word components in Russian, digit by digit.
    """
    units = ['ноль', 'один', 'два', 'три', 'четыре', 'пять', 'шесть', 'семь', 'восемь', 'девять']
    return ' '.join(units[int(digit)] for digit in str(n))

# Update the normalize_text_with_numbers to handle large numbers by reading them digit by digit
def normalize_text_with_numbers(text):
    # Detect all standalone numbers in the text
    detected_numbers = detect_numbers(text)
    # Sort detected numbers by their starting index in descending order
    detected_numbers.sort(key=lambda x: x['start'], reverse=True)
    
    # Replace each number with its normalized form
    for num in detected_numbers:
        number_value = int(num['number'])
        # For large numbers that are out of the range of the 'number_to_words' function, use 'number_to_words_digit_by_digit'
        if number_value >= 1_000_000_000_000:
            normalized_number = number_to_words_digit_by_digit(number_value)
        else:
            normalized_number = number_to_words(number_value)
        # Replace the original number in the text with its normalized form
        text = text[:num['start']] + normalized_number + text[num['end']:]
    
    return text


def normalize_phone_number(phone_number):
    # Strip the phone number of all non-numeric characters
    digits = re.sub(r'\D', '', phone_number)

    # Define the segments for the Russian phone number
    segments = {
        'country_code': digits[:1],  # +7 or 8
        'area_code': digits[1:4],    # 495
        'block_1': digits[4:7],      # 123
        'block_2': digits[7:9],      # 45
        'block_3': digits[9:11],     # 67
    }

    # Normalizing the country code
    if segments['country_code'] == '8':
        segments['country_code'] = 'восемь'
    elif segments['country_code'] == '7':
        segments['country_code'] = 'плюс семь'

    # Normalize each segment using the number_to_words function
    normalized_segments = {
        key: number_to_words(int(value)) if key != 'country_code' else value
        for key, value in segments.items()
    }

    # Combine the segments into the final spoken form
    spoken_form = ' '.join(normalized_segments.values())

    return spoken_form

# Correcting the phone number normalization function to handle various formats correctly

def normalize_text_with_phone_numbers(text):
    # Detect all phone numbers in the text
    phone_pattern = re.compile(
        r"(?:\+7|8)\s*\(?\d{3}\)?\s*\d{3}[-\s]?\d{2}[-\s]?\d{2}|8\d{10}"
    )
    # We use finditer here instead of findall to get the match objects, which will include the start and end indices.
    matches = list(phone_pattern.finditer(text))
    detected_phone_numbers = [{'phone': match.group().strip(), 'start': match.start(), 'end': match.end()} for match in matches]

    # Sort detected phone numbers by their starting index in descending order
    # This ensures that when we replace them, we don't mess up the indices of the remaining phone numbers
    detected_phone_numbers.sort(key=lambda x: x['start'], reverse=True)
    
    # Replace each phone number with its normalized form
    for pn in detected_phone_numbers:
        normalized_phone = normalize_phone_number(pn['phone'])
        # Replace the original phone number in the text with its normalized form
        text = text[:pn['start']] + normalized_phone + text[pn['end']:]
    
    return text

# Full function that detects and converts currency in a text to its full Russian word representation
def currency_normalization(text):
    """
    Detects currency amounts in the text and converts them to their word representations in Russian.
    """
    # Helper function to resolve the correct form of the currency units
    def russian_plural(number, units):
        if number % 10 == 1 and number % 100 != 11:
            return units[0]
        elif 2 <= number % 10 <= 4 and (number % 100 < 10 or number % 100 >= 20):
            return units[1]
        else:
            return units[2]

    # Function to convert a currency amount into its word components in Russian
    def currency_to_words(amount, currency='rub'):
        # Define the currency units and subunits
        currencies = {
            'rub': (['рубль', 'рубля', 'рублей'], ['копейка', 'копейки', 'копеек']),
            'usd': (['доллар', 'доллара', 'долларов'], ['цент', 'цента', 'центов']),
            'eur': (['евро', 'евро', 'евро'], ['евроцент', 'евроцента', 'евроцентов']),  # Euro has invariable form
            'gbp': (['фунт', 'фунта', 'фунтов'], ['пенс', 'пенса', 'пенсов']),
            'uah': (['гривна', 'гривны', 'гривен'], ['копейка', 'копейки', 'копеек']),
        }

        # Get the correct currency units
        main_units, sub_units = currencies.get(currency, currencies['rub'])

        # Separate the amount into main and subunits
        main_amount = int(amount)
        sub_amount = int(round((amount - main_amount) * 100))

        # Convert numbers to words
        main_words = number_to_words(main_amount) + ' ' + russian_plural(main_amount, main_units)
        sub_words = ''

        # Add subunits if present
        if sub_amount > 0:
            sub_words = number_to_words(sub_amount) + ' ' + russian_plural(sub_amount, sub_units)

        # Combine main and subunit words
        full_currency_words = main_words.strip()
        if sub_words:
            full_currency_words += ' ' + sub_words.strip()

        return full_currency_words

    # Define currency patterns for detection
    currency_patterns = {
        'rub': [r'(\d+(?:\.\d\d)?)\s*(руб(л(ей|я|ь))?|₽)', r'(\d+(?:\.\d\d)?)\s*RUB'],
        'usd': [r'(\d+(?:\.\d\d)?)\s*(доллар(ов|а|ы)?|\$)', r'(\d+(?:\.\d\d)?)\s*USD', r'\$(\d+(?:\.\d\d)?)'],
        'eur': [r'(\d+(?:\.\d\d)?)\s*(евро|€)', r'(\d+(?:\.\d\d)?)\s*EUR', r'(\d+)\s*€'],
        'gbp': [r'(\d+(?:\.\d\d)?)\s*(фунт(ов|а|ы)?|£)', r'(\d+(?:\.\d\d)?)\s*GBP', r'£(\d+)'],
        'uah': [r'(\d+(?:\.\d\d)?)\s*(грив(ен|ны|на)|₴)', r'(\d+(?:\.\d\d)?)\s*UAH', r'(\d+)\s*₴'],
    }

    # Detect and convert currencies in the text
    def detect_currency(text):
        # Check each currency pattern to find matches
        for currency_code, patterns in currency_patterns.items():
            for pattern in patterns:
                matches = re.finditer(pattern, text)
                for match in matches:
                    # Extract the amount and convert it to words
                    amount = float(match.group(1))
                    currency_words = currency_to_words(amount, currency_code)
                    # Replace the original amount with its word representation in the text
                    text = re.sub(pattern, currency_words, text, count=1)

        return text

    # Run the detection and conversion on the input text
    return detect_currency(text)

# TODO: All this stuff about dates is a bit messy.
def number_to_words_ordinal_for_year(n, case='nominative'):
    """
    Converts a year number into its ordinal word form in Russian.
    Example: 1988 -> "тысяча девятьсот восемьдесят восьмой"
    Supports nominative and prepositional cases for phrases like "в 2021-м году".
    """
    if not isinstance(n, int) or n <= 0:
        return ''

    cardinal_words = number_to_words(n).split()
    if not cardinal_words:
        return ''

    # Fix for "две тысячи" -> "двухтысячный" for year 2000
    if n == 2000:
        return 'двухтысячный' if case == 'nominative' else 'двухтысячном'
    
    last_word = cardinal_words[-1]
    
    ordinal_endings = {
        'один': ('первый', 'первом'), 'два': ('второй', 'втором'), 'три': ('третий', 'третьем'),
        'четыре': ('четвёртый', 'четвёртом'), 'пять': ('пятый', 'пятом'), 'шесть': ('шестой', 'шестом'),
        'семь': ('седьмой', 'седьмом'), 'восемь': ('восьмой', 'восьмом'), 'девять': ('девятом'),
        'десять': ('десятый', 'десятом'), 'одиннадцать': ('одиннадцатый', 'одиннадцатом'),
        'двенадцать': ('двенадцатый', 'двенадцатом'), 'тринадцать': ('тринадцатый', 'тринадцатом'),
        'четырнадцать': ('четырнадцатый', 'четырнадцатом'), 'пятнадцать': ('пятнадцатый', 'пятнадцатом'),
        'шестнадцать': ('шестнадцатый', 'шестнадцатом'), 'семнадцать': ('семнадцатый', 'семнадцатом'),
        'восемнадцать': ('восемнадцатый', 'восемнадцатом'), 'девятнадцать': ('девятнадцатый', 'девятнадцатом'),
        'двадцать': ('двадцатый', 'двадцатом'), 'тридцать': ('тридцатый', 'тридцатом'),
        'сорок': ('сороковой', 'сороковом'), 'пятьдесят': ('пятидесятый', 'пятидесятом'),
        'шестьдесят': ('шестидесятый', 'шестидесятом'), 'семьдесят': ('семидесятый', 'семидесятом'),
        'восемьдесят': ('восьмидесятый', 'восьмидесятом'), 'девяносто': ('девяностый', 'девяностом'),
        'сто': ('сотый', 'сотом'), 'двести': ('двухсотый', 'двухсотом'),
        'триста': ('трёхсотый', 'трёхсотом'), 'четыреста': ('четырёхсотый', 'четырёхсотом'),
        'пятьсот': ('пятисотый', 'пятисотом'), 'шестьсот': ('шестисотый', 'шестисотом'),
        'семьсот': ('семисотый', 'семисотом'), 'восемьсот': ('восьмисотый', 'восьмисотом'),
        'девятьсот': ('девятисотый', 'девятисотом'), 'тысяча': ('тысячный', 'тысячном'),
        'тысячи': ('тысячный', 'тысячном'), 'тысяч': ('тысячный', 'тысячном')
    }
    
    case_idx = 1 if case == 'prepositional' else 0
    
    if last_word in ordinal_endings:
        cardinal_words[-1] = ordinal_endings[last_word][case_idx]
    
    if len(cardinal_words) > 1 and cardinal_words[-2] == 'одна' and cardinal_words[-1].startswith('тысячн'):
        cardinal_words.pop(-2)

    return ' '.join(cardinal_words)

# Updated function to normalize dates in a given text with month names and ordinal days
def normalize_dates(text):
    # Month names in Russian in the genitive case
    month_names = {
        '01': 'января', '02': 'февраля', '03': 'марта',
        '04': 'апреля', '05': 'мая', '06': 'июня',
        '07': 'июля', '08': 'августа', '09': 'сентября',
        '10': 'октября', '11': 'ноября', '12': 'декабря'
    }

    # Regular expression for matching dates in DD.MM.YYYY format
    date_pattern = re.compile(r'\b(\d{2})\.(\d{2})\.(\d{4})\b')
    
    # Regex for years
    # 1. 1988 г. or 1988 год
    year_pattern_1 = re.compile(r'\b(\d{4})\s*(г\.|год)\b', re.IGNORECASE)
    # 2. в 2021-м
    year_pattern_2 = re.compile(r'\bв\s+(\d{4})-м\b', re.IGNORECASE)
    # 3. 1766-й
    year_pattern_3 = re.compile(r'\b(\d{4})-й\b', re.IGNORECASE)


    # Function to normalize a single date
    def normalize_date_ddmmyyyy(match):
        day, month, year = match.groups()
        day_word = number_to_words_ordinal(int(day))
        year_word = number_to_words(int(year))
        month_name = month_names.get(month, '')
        return f'{day_word} {month_name} {year_word} года'
    
    def replacer_year_1(match):
        year = int(match.group(1))
        year_words = number_to_words_ordinal_for_year(year, 'nominative')
        # Если после года было сокращение "г.", заменяем его на "год" TODO: fix this buggy logic
        original_suffix = match.group(2)
        if 'г' in original_suffix.lower():
            return f'{year_words} год'
        return f'{year_words} {original_suffix}'

    def replacer_year_2(match):
        year = int(match.group(1))
        year_words = number_to_words_ordinal_for_year(year, 'prepositional')
        return f'в {year_words}'

    def replacer_year_3(match):
        year = int(match.group(1))
        year_words = number_to_words_ordinal_for_year(year, 'nominative')
        return f'{year_words}'

    def number_to_words_ordinal(n):
        """
        Convert a number into its ordinal word components in Russian. This function is specific to days of the month,
        where ordinal numbers are required.
        """
        ordinal_days = {
            1: 'первое', 2: 'второе', 3: 'третье', 4: 'четвёртое', 5: 'пятое',
            6: 'шестое', 7: 'седьмое', 8: 'восьмое', 9: 'девятое', 10: 'десятое',
            11: 'одиннадцатое', 12: 'двенадцатое', 13: 'тринадцатое', 14: 'четырнадцатое', 15: 'пятнадцатое',
            16: 'шестнадцатое', 17: 'семнадцатое', 18: 'восемнадцатое', 19: 'девятнадцатое', 20: 'двадцатое',
            21: 'двадцать первое', 22: 'двадцать второе', 23: 'двадцать третье', 24: 'двадцать четвёртое',
            25: 'двадцать пятое', 26: 'двадцать шестое', 27: 'двадцать седьмое', 28: 'двадцать восьмое',
            29: 'двадцать девятое', 30: 'тридцатое', 31: 'тридцать первое'
        }
        return ordinal_days.get(n, '')
    
    # Process years first, then full dates
    normalized_text = text
    normalized_text = year_pattern_1.sub(replacer_year_1, normalized_text)
    normalized_text = year_pattern_2.sub(replacer_year_2, normalized_text)
    normalized_text = year_pattern_3.sub(replacer_year_3, normalized_text)
    normalized_text = date_pattern.sub(normalize_date_ddmmyyyy, normalized_text)

    return normalized_text

def replace_hyphenated_words(text):
    """
    Заменяет дефисы на пробелы в словах, кроме исключений.

    Args:
        text: Входной русский текст.

    Returns:
        Текст, в котором дефисы в составных словах заменены на пробелы.
    """
    # Список суффиксов и префиксов, указывающих на то, что дефис НЕ нужно заменять
    # (частицы, наречия и т.д.)
    # Можно расширить при необходимости
    exception_suffixes = ('-то', '-либо', '-нибудь', '-ка', '-таки')
    exception_prefixes = (
                            'кое-', 'по-', 'серо-', 
                            'бело-', 'черно-', 'светло-',
                            'темно-', 'ярко-'
                         )
    # Паттерн для поиска слов с дефисом.
    # \b - граница слова
    # [а-яА-ЯёЁ]+ - одна или более русских букв
    # (?:-[а-яА-ЯёЁ]+)+ - один или более сегментов "-буквы" (незахватывающая группа)
    pattern = re.compile(r'\b[а-яА-ЯёЁ]+(?:-[а-яА-ЯёЁ]+)+\b', re.IGNORECASE)

    def replacer(match):
        word = match.group(0)
        word_lower = word.lower()

        # Проверяем, не является ли слово исключением (по префиксу или суффиксу)
        is_exception = False
        if word_lower.startswith(exception_prefixes):
             # Дополнительная проверка для "по-", чтобы не заменять "по-новому" и т.п.,
             # но и не трогать "по-английски". Пока оставляем все "по-" как исключения.
             # Можно добавить более сложную логику, если нужно различать.
            is_exception = True
        elif word_lower.endswith(exception_suffixes):
            is_exception = True
        # Можно добавить проверку на полные слова-исключения, если нужно:
        elif word_lower in {'во-первых', 'во-вторых'}:
            is_exception = True

        if is_exception:
            return word # Возвращаем слово без изменений
        else:
            # Заменяем все дефисы на пробелы в найденном слове
            return word.replace('-', ' ')

    # Применяем замену ко всему тексту
    processed_text = pattern.sub(replacer, text)
    return processed_text

def normalize_all(text, expand=False, dates=True, currency=False, phone_numbers=False, numbers=True, cyrrilize=False, no_hyphen=False):
    """
    Normalize Russian text by cleaning, expanding abbreviations, normalizing dates, currency, phone numbers,
    and numbers. Optionally, convert text to Cyrillic script.
    """
    # Если в тексте в сложных словах вместо дефиса "-" встречается "–" (длинный дефис),
    # заменяем его на обычный дефис "-", иначе может глючить ruaccent
    text = re.sub(r'([а-яА-ЯёЁ])–([а-яА-ЯёЁ])', r'\1-\2', text)

    # Если в тексте есть дефис "–", который не является частью сложного слова (окружен пробельными символами
    # или стоит в начале/конце строки),
    # Заменяем его на длинное тире "—"
    text = re.sub(r'(?<![а-яА-ЯёЁ])–(?![а-яА-ЯёЁ])', '—', text)

    # F5_TTS не любит кавычки-ёлочки и скобки, поэтому просто удаляем их
    text = re.sub(r'[«»“”(){}]', '', text)
    # Удаляем лишние знаки препинания, оставляя только один экземпляр
    text = re.sub(r'([.!?])([.!?]+)', r'\1', text)

    # Если предложение заканчивается переносом строки без знака препинания (например, заголовок),   
    # ставим точку в конце предложения
    text = re.sub(r'([а-яА-ЯёЁa-zA-Z\d]+)(\n+)', r'\1. ', text)

    # Сплющиваем текст, убирая переносы строк и лишние пробелы
    text = re.sub(r'\n+', ' ', text)
    text = re.sub(r'\r+', '', text)
    text = re.sub(r'\t+', ' ', text)
    
    # Удаляем множественные пробелы
    text = re.sub(r'\s+', ' ', text).strip()

    if no_hyphen:
        text = replace_hyphenated_words(text)
    if dates:
        text = normalize_dates(text)
    if currency:
        text = currency_normalization(text)
    if phone_numbers:
        text = normalize_text_with_phone_numbers(text)
    if numbers:
        text = normalize_text_with_numbers(text)
    if cyrrilize:
        text = cyrrilize_text(text)
    if expand:  
        text = expand_abbreviations(text)
    return text
