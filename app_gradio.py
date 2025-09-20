import gradio as gr
import os
import pandas as pd
import uuid
import soundfile as sf
from pydub import AudioSegment

# Предполагается, что скрипт запускается из корневой папки проекта f5-book
from utils.model_inference import TTSInference
from text.processor import TextProcessor

# --- Конфигурация и инициализация ---
print("Инициализация TTS модели. Это может занять некоторое время...")
try:
    tts_engine = TTSInference()
    print("Модель TTS успешно инициализирована.")
except Exception as e:
    print(f"КРИТИЧЕСКАЯ ОШИБКА: Не удалось загрузить модель TTS: {e}")
    tts_engine = None

print("Инициализация обработчика текста...")
try:
    text_processor = TextProcessor()
    print("Обработчик текста инициализирован.")
except Exception as e:
    print(f"КРИТИЧЕСКАЯ ОШИБКА: Не удалось инициализировать обработчик текста: {e}")
    text_processor = None

# Настройка путей
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REFERENCES_DIR = os.path.join(BASE_DIR, 'references')
OUTPUT_DIR = os.path.join(BASE_DIR, 'output')
REFERENCES_CSV = os.path.join(BASE_DIR, 'references.csv')

os.makedirs(OUTPUT_DIR, exist_ok=True)

# --- Вспомогательные функции ---
def load_references():
    """Загружает информацию о референсных голосах из CSV."""
    try:
        df = pd.read_csv(REFERENCES_CSV, sep='|', header=None, names=['voice_name', 'filename_base', 'reference_text'])
        return df.to_dict('records')
    except FileNotFoundError:
        print(f"ВНИМАНИЕ: Файл {REFERENCES_CSV} не найден.")
        return []

available_voices = load_references()
# Создаем словарь для быстрого доступа к данным голоса по его имени
voice_data_map = {voice['filename_base']: voice for voice in available_voices}
# Создаем список имен для dropdown
voice_choices = [voice['filename_base'] for voice in available_voices]


def process_file_to_chunks(input_file, chunk_size):
    """
    Обрабатывает текстовый файл, используя TextProcessor, и возвращает статус и готовый текст.
    """
    if input_file is None or text_processor is None:
        return "Ошибка: Файл не загружен или обработчик текста не инициализирован.", ""

    try:
        # Читаем текст из временного файла Gradio
        with open(input_file.name, 'r', encoding='utf-8') as f:
            raw_text = f.read()

        # Используем process_text, который возвращает список обработанных чанков
        # max_length в process_text ожидает количество символов, а не слов.
        # Мы передаем chunk_size как max_length.
        processed_chunks = text_processor.process_text(raw_text, max_length=chunk_size)

        if not processed_chunks:
            return "Ошибка: Обработчик не вернул ни одного чанка. Возможно, текст пуст.", ""

        # Соединяем чанки через два переноса строки для наглядности в редакторе
        final_text = "\n\n".join(processed_chunks)

        return f"Текст успешно обработан и разбит на {len(processed_chunks)} чанков.", final_text
    except Exception as e:
        return f"Ошибка при обработке файла: {e}", ""



def search_and_replace(text, search_term, replace_term):
    """Выполняет поиск и замену в тексте."""
    if not search_term:
        return text # Ничего не делаем, если поле поиска пустое
    new_text = text.replace(search_term, replace_term)
    return new_text


def run_synthesis(source_choice, processed_text, raw_file_input, ref_voice_name, speed, remove_silence, randomize_seed, seed):
    """Запускает синтез речи."""
    if tts_engine is None:
        return None, "Ошибка: модель TTS не загружена."

    text_to_synthesize = ""
    is_preprocessed = False

    # 1. Определяем источник текста
    if source_choice == "Из редактора (обработанный)":
        if not processed_text.strip():
            return None, "Ошибка: Текст в редакторе пуст."
        text_to_synthesize = processed_text
        # Считаем, что текст из редактора уже прошел обработку
        is_preprocessed = True
    elif source_choice == "Из нового файла (сырой)":
        if raw_file_input is None:
            return None, "Ошибка: Файл с сырым текстом не загружен."
        with open(raw_file_input.name, 'r', encoding='utf-8') as f:
            text_to_synthesize = f.read()
        is_preprocessed = False
    else:
        return None, "Ошибка: Неизвестный источник текста."

    # 2. Получаем информацию о референсном голосе
    if not ref_voice_name or ref_voice_name not in voice_data_map:
        return None, "Ошибка: Выбран неверный референсный голос."

    ref_voice_info = voice_data_map[ref_voice_name]
    ref_audio_path = os.path.join(REFERENCES_DIR, f"{ref_voice_info['filename_base']}.wav")
    ref_text_content = ref_voice_info['reference_text']

    # 3. Запуск синтеза
    try:
        print(f"Запуск синтеза... Предобработанный текст: {is_preprocessed}")
        
        # Выбираем нужный метод инференса
        if is_preprocessed:
             # Заменяем двойные переносы строк на одинарные, как ожидает модель
            text_to_synthesize_cleaned = text_to_synthesize.replace('\n\n', '\n')
            
            audio_data_tuple, _, used_seed = tts_engine.infer_from_preprocessed_text(
                ref_audio_input_path=ref_audio_path,
                ref_text_input=ref_text_content,
                preprocessed_text=text_to_synthesize_cleaned,
                remove_silence=remove_silence,
                speed=speed,
                randomize_seed=randomize_seed,
                seed_input=int(seed)
            )
        else:
            audio_data_tuple, _, used_seed = tts_engine.infer_from_text(
                ref_audio_input_path=ref_audio_path,
                ref_text_input=ref_text_content,
                gen_text_input=text_to_synthesize,
                remove_silence=remove_silence,
                speed=speed,
                randomize_seed=randomize_seed,
                seed_input=int(seed)
            )

        if audio_data_tuple is None:
            raise RuntimeError("Синтез не вернул аудиоданные.")

        sample_rate, waveform_data = audio_data_tuple

        # 4. Сохранение результата
        output_filename = f"synth_{uuid.uuid4().hex[:8]}.wav"
        output_filepath = os.path.join(OUTPUT_DIR, output_filename)
        sf.write(output_filepath, waveform_data, sample_rate)

        return output_filepath, f"Синтез успешно завершен! Seed: {used_seed}. Файл сохранен в {output_filepath}"

    except Exception as e:
        print(f"Ошибка во время синтеза: {e}")
        return None, f"Произошла ошибка во время синтеза: {e}"


def search_and_highlight(text, search_term):
    """Находит все вхождения search_term в text и возвращает формат для HighlightedText."""
    if not search_term:
        return [] # Если поиск пуст, подсветка не нужна
    
    # Это упрощенная реализация. Для более сложных случаев (например, игнорирование регистра)
    # можно использовать модуль re.
    parts = text.split(search_term)
    result = []
    for i, part in enumerate(parts):
        if part:
            result.append((part, None))
        if i < len(parts) - 1:
            result.append((search_term, "Найдено"))
    return result


# --- Интерфейс Gradio ---
with gr.Blocks(theme=gr.themes.Soft()) as demo:
    gr.Markdown("# F5-Book: Подготовка текста и синтез речи")

    # Переменная для хранения текста между вкладками
    processed_text_state = gr.State("")

    with gr.Tabs() as tabs:
        # --- ВКЛАДКА 1: ПОДГОТОВКА ТЕКСТА ---
        with gr.TabItem("1. Подготовка текста", id=0) as tab1:
            gr.Markdown("## Шаг 1: Загрузите и обработайте текстовый файл")
            with gr.Row():
                with gr.Column(scale=1):
                    file_input = gr.File(label="Загрузите .txt файл", file_types=['.txt'])
                    chunk_size_slider = gr.Slider(minimum=50, maximum=500, value=160, step=10, label="Размер чанка (символов)")
                    process_button = gr.Button("Обработать текст", variant="primary")
                with gr.Column(scale=2):
                    status_box_prep = gr.Textbox(label="Статус обработки", interactive=False)

        # --- ВКЛАДКА 2: РЕДАКТОР ---
        with gr.TabItem("2. Редактор", id=1) as tab2:
            gr.Markdown("## Шаг 2: Проверьте и отредактируйте подготовленный текст")
            
            with gr.Row():
                editor_textbox = gr.Textbox(label="Отредактируйте текст (чанки разделены пустой строкой)", lines=20, interactive=True, scale=2)

                # gr.Markdown("### Результат поиска с подсветкой")
                highlighted_output = gr.HighlightedText(
                    label="Результат поиска",
                    show_legend=True,
                    color_map={"Найдено": "yellow"}
                )
                with gr.Column(scale=1):
                    search_input = gr.Textbox(label="Найти", placeholder="Что искать...")
                    replace_input = gr.Textbox(label="Заменить на", placeholder="Чем заменить...")
                    replace_button = gr.Button("Заменить все")
                   


        # --- ВКЛАДКА 3: СИНТЕЗ РЕЧИ ---
        with gr.TabItem("3. Синтез речи", id=2) as tab3:
            gr.Markdown("## Шаг 3: Синтезируйте аудио")
            with gr.Row():
                with gr.Column(scale=1):
                    source_choice_radio = gr.Radio(
                        choices=["Из редактора (обработанный)", "Из нового файла (сырой)"],
                        value="Из редактора (обработанный)",
                        label="Источник текста для синтеза"
                    )
                    raw_file_upload = gr.File(label="Загрузите .txt с сырым текстом", file_types=['.txt'], visible=False)
                    
                    ref_voice_dropdown = gr.Dropdown(choices=voice_choices, label="Референсный голос", value=voice_choices[0] if voice_choices else None)
                    
                    speed_slider = gr.Slider(minimum=0.5, maximum=2.0, value=1.0, step=0.1, label="Скорость")
                    
                    with gr.Row():
                        remove_silence_checkbox = gr.Checkbox(label="Удалять тишину", value=False)
                        randomize_seed_checkbox = gr.Checkbox(label="Случайный Seed", value=True)
                    
                    seed_input = gr.Number(label="Seed", value=42, interactive=True)

                    synthesize_button = gr.Button("Синтезировать", variant="primary")

                with gr.Column(scale=1):
                    audio_output = gr.Audio(label="Результат синтеза")
                    status_box_synth = gr.Textbox(label="Статус синтеза", interactive=False)

    # --- Логика взаимодействия компонентов ---

    # 1. Обработка файла и переход в редактор
    def process_and_switch_tab(input_file, chunk_size):
        status, processed_text = process_file_to_chunks(input_file, chunk_size)
        # Возвращаем обновленный статус, текст для редактора и State, и команду для переключения таба
        return status, processed_text, processed_text, gr.Tabs(selected=1)

    process_button.click(
        fn=process_and_switch_tab,
        inputs=[file_input, chunk_size_slider],
        outputs=[status_box_prep, editor_textbox, processed_text_state, tabs]
    )

    # 2. Поиск и замена в редакторе
    replace_button.click(
        fn=search_and_replace,
        inputs=[editor_textbox, search_input, replace_input],
        outputs=[editor_textbox]
    )
    
    # 3. Обновление State при ручном редактировании текста и подсветка
    @editor_textbox.change(inputs=[editor_textbox, search_input], outputs=[processed_text_state, highlighted_output])
    def update_state_and_highlight(text, search_term):
        highlight_data = search_and_highlight(text, search_term)
        return text, highlight_data

    # 4. Показать/скрыть поле для загрузки сырого файла
    def toggle_raw_file_upload(choice):
        return gr.File(visible=(choice == "Из нового файла (сырой)"))

    source_choice_radio.change(
        fn=toggle_raw_file_upload,
        inputs=[source_choice_radio],
        outputs=[raw_file_upload]
    )

    # 5. Запуск синтеза
    synthesize_button.click(
        fn=run_synthesis,
        inputs=[
            source_choice_radio,
            processed_text_state, # Берем текст из State
            raw_file_upload,
            ref_voice_dropdown,
            speed_slider,
            remove_silence_checkbox,
            randomize_seed_checkbox,
            seed_input
        ],
        outputs=[audio_output, status_box_synth]
    )

    # 6. Обновление подсветки при вводе в поле поиска
    search_input.change(
        fn=search_and_highlight,
        inputs=[editor_textbox, search_input],
        outputs=[highlighted_output]
    )



if __name__ == "__main__":
    if tts_engine is None or text_processor is None:
        print("\nКРИТИЧЕСКАЯ ОШИБКА: Не удалось запустить приложение из-за проблем с инициализацией.")
        print("Пожалуйста, проверьте сообщения об ошибках выше.")
    else:
        print("\nЗапуск интерфейса Gradio...")
        demo.launch()