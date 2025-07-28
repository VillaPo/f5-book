import os
import uuid
import pandas as pd
import soundfile as sf
from pydub import AudioSegment
from werkzeug.utils import secure_filename
# Добавляем jsonify для асинхронных ответов и session для хранения состояния
from flask import Flask, request, render_template, url_for, flash, jsonify, session

from utils.model_inference import TTSInference

# --- Конфигурация ---
app = Flask(__name__)
# Секретный ключ обязателен для работы сессий
app.secret_key = os.urandom(24)

# Настройка путей к папкам
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
REFERENCES_DIR = os.path.join(BASE_DIR, 'references')
INPUT_DIR = os.path.join(BASE_DIR, 'input')
OUTPUT_DIR = os.path.join(BASE_DIR, 'static', 'audio_output')
REFERENCES_CSV = os.path.join(BASE_DIR, 'references.csv')

os.makedirs(INPUT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# --- Инициализация модели ---
print("Инициализация TTS модели. Это может занять некоторое время...")
try:
    tts_engine = TTSInference()
    print("Модель TTS успешно инициализирована.")
except Exception as e:
    print(f"КРИТИЧЕСКАЯ ОШИБКА: Не удалось загрузить модель TTS: {e}")
    tts_engine = None

# --- Вспомогательные функции ---
def load_references():
    try:
        df = pd.read_csv(REFERENCES_CSV, sep='|', header=None, names=['voice_name', 'filename_base', 'reference_text'])
        return df.to_dict('records')
    except FileNotFoundError:
        print(f"ВНИМАНИЕ: Файл {REFERENCES_CSV} не найден.")
        return []

available_voices = load_references()
voice_data_map = {voice['filename_base']: voice for voice in available_voices}

# --- Роуты Flask ---
@app.route('/')
def index():
    """Отображает главную страницу, используя сохраненные в сессии данные."""
    # Получаем сохраненные данные формы из сессии или используем значения по умолчанию
    saved_form_data = {
        'reference_name': session.get('reference_name', available_voices[3]['filename_base'] if available_voices else ''),
        'text_to_synthesize': session.get('text_to_synthesize', ''),
        'output_name': session.get('output_name', ''),
        'bitrate': session.get('bitrate', 128),
        'speed': session.get('speed', 1.0),
        'seed': session.get('seed', 42),
        'cross_fade_duration': session.get('cross_fade_duration', 0.0),
        'randomize_seed': session.get('randomize_seed', True),
        'remove_silence': session.get('remove_silence', False)
    }
    return render_template('index.html', voices=available_voices, saved_form=saved_form_data)

@app.route('/synthesize', methods=['POST'])
def synthesize():
    """Обрабатывает AJAX-запрос на синтез речи и возвращает JSON."""
    if tts_engine is None:
        return jsonify({'success': False, 'message': 'Ошибка сервера: модель TTS не загружена.'}), 500

    # 1. Получаем данные из формы и сохраняем в сессию
    form_data = request.form.to_dict()
    session.update(form_data) # Сохраняем все текстовые поля
    session['randomize_seed'] = 'randomize_seed' in request.form
    session['remove_silence'] = 'remove_silence' in request.form

    text_to_synthesize = request.form.get('text_to_synthesize', '').strip()
    file_input = request.files.get('file_input')
    reference_name = request.form.get('reference_name')
    output_name = request.form.get('output_name', '').strip()

    # --- Валидация входных данных ---
    if file_input and file_input.filename != '':
        filename = secure_filename(file_input.filename)
        if not filename.lower().endswith('.txt'):
            return jsonify({'success': False, 'message': 'Неверный формат файла. Пожалуйста, загрузите .txt файл.'}), 400
        
        filepath = os.path.join(INPUT_DIR, filename)
        file_input.save(filepath)
        with open(filepath, 'r', encoding='utf-8') as f:
            text_to_synthesize = f.read().strip()
        session['text_to_synthesize'] = '' # Очищаем текстовое поле, так как использовали файл
        if not output_name:
            output_name = os.path.splitext(filename)[0]
            session['output_name'] = output_name

    if not text_to_synthesize:
        return jsonify({'success': False, 'message': 'Ошибка: текст для синтеза не предоставлен.'}), 400

    if not reference_name or reference_name not in voice_data_map:
        return jsonify({'success': False, 'message': 'Ошибка: выбран неверный референсный голос.'}), 400

    # 2. Получаем параметры синтеза
    try:
        bitrate = int(request.form.get('bitrate', 128))
        speed = float(request.form.get('speed', 1.0))
        seed = int(request.form.get('seed', 42))
        cross_fade_duration = float(request.form.get('cross_fade_duration', 0.0))
        randomize_seed = 'randomize_seed' in request.form
        remove_silence = 'remove_silence' in request.form
    except (ValueError, TypeError):
        return jsonify({'success': False, 'message': 'Ошибка: неверный формат числовых параметров.'}), 400

    # 3. Подготовка путей и имени файла
    if not output_name:
        output_name = f"synth_{uuid.uuid4().hex[:8]}"
    
    output_filename_mp3 = f"{secure_filename(output_name)}.mp3"
    output_filepath = os.path.join(OUTPUT_DIR, output_filename_mp3)

    ref_voice_info = voice_data_map[reference_name]
    ref_audio_path = os.path.join(REFERENCES_DIR, f"{ref_voice_info['filename_base']}.wav")
    ref_text_content = ref_voice_info['reference_text']

    # 4. Запуск синтеза
    try:
        audio_data_tuple, _, used_seed = tts_engine.infer_from_text(
            ref_audio_input_path=ref_audio_path,
            ref_text_input=ref_text_content,
            gen_text_input=text_to_synthesize,
            remove_silence=remove_silence,
            randomize_seed=randomize_seed,
            seed_input=seed,
            speed=speed,
            cross_fade_duration=cross_fade_duration,
            nfe_step=36,
            show_info=app.logger.info
        )
        
        if audio_data_tuple is None:
            raise RuntimeError("Синтез не вернул аудиоданные.")

        sample_rate, waveform_data = audio_data_tuple

        # 5. Сохранение результата в MP3
        temp_wav_path = os.path.join(OUTPUT_DIR, f"temp_{uuid.uuid4().hex}.wav")
        sf.write(temp_wav_path, waveform_data, sample_rate)
        audio_segment = AudioSegment.from_wav(temp_wav_path)
        audio_segment.export(output_filepath, format="mp3", bitrate=f"{bitrate}k")
        os.remove(temp_wav_path)

        # 6. Возвращаем JSON с URL на готовый файл
        audio_url = url_for('static', filename=f'audio_output/{output_filename_mp3}')
        return jsonify({
            'success': True,
            'audio_url': audio_url,
            'message': f"Синтез успешно завершен! Seed: {used_seed}"
        })

    except Exception as e:
        app.logger.error(f"Ошибка во время синтеза: {e}", exc_info=True)
        return jsonify({'success': False, 'message': f'Произошла ошибка во время синтеза: {e}'}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
