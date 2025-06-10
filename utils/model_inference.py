
import os
import json
import tempfile
from tqdm import tqdm
import numpy as np
import soundfile as sf
import torch
import torchaudio
from functools import lru_cache

from cached_path import cached_path

from f5_tts.infer.utils_infer import (
    infer_batch_process,
    load_model,
    load_vocoder,
    preprocess_ref_audio_text,
    remove_silence_for_generated_wav,
    save_spectrogram,
    tempfile_kwargs,
)
from f5_tts.model import DiT
from text.processor import TextProcessor

text_processor = TextProcessor()

DEFAULT_TTS_MODEL_CFG = [
    "/home/alexpo/tts_ru/f5-book/F5-TTS/ckpts/F5TTS_v1_Base/model_240000_inference.safetensors",
    "/home/alexpo/tts_ru/f5-book/F5-TTS/ckpts/F5TTS_v1_Base/vocab.txt",
    json.dumps(dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)),
]

# load models

vocoder = load_vocoder()

def load_tts_model():
    ckpt_path = str(cached_path(DEFAULT_TTS_MODEL_CFG[0]))
    vokab_path = str(cached_path(DEFAULT_TTS_MODEL_CFG[1]))
    model_cfg = json.loads(DEFAULT_TTS_MODEL_CFG[2])
    return load_model(DiT, model_cfg, ckpt_path, vocab_file=vokab_path)

ema_model = load_tts_model()

@lru_cache(maxsize=1000)  # NOTE. need to ensure params of infer() hashable
def infer(
    ref_audio_orig,
    ref_text,
    gen_text,
    model,
    remove_silence,
    seed,
    cross_fade_duration=0.15,
    nfe_step=32,
    speed=1,
    show_info=print
):
    """
    Generate audio from text using the F5 TTS model.
    
    Args:
        ref_audio_orig (str): Path to the reference audio file.
        ref_text (str): Reference text for the audio.
        gen_text (str): Text to generate audio for.
        model: The TTS model to use for inference.
        remove_silence (bool): Whether to remove silence from the generated audio.
        seed (int): Random seed for reproducibility.
        cross_fade_duration (float): Duration of cross-fade in seconds.
        nfe_step (int): Number of function evaluations per step.
        speed (float): Speed factor for the generated audio.

    Returns:
        np.ndarray: Generated audio waveform.
    """
    # Set inference seed
    if seed < 0 or seed > 2**31 - 1:
        show_info("Warning: seed must be in range [0, 2**31 - 1]. Using random seed instead.")
        seed = np.random.randint(0, 2**31 - 1)
    torch.manual_seed(seed)
    used_seed = seed
    
    ref_audio, ref_text = preprocess_ref_audio_text(ref_audio_orig, ref_text, show_info=show_info)

    # Preprocess and split input text into batches
    audio, sr = torchaudio.load(ref_audio)
    # max_len = int(len(ref_text.encode("utf-8")) / (audio.shape[-1] / sr) * (22 - audio.shape[-1] / sr) * speed)
    max_len = int(151 * speed) # works well for me
    gen_text_batches = text_processor.process_text(gen_text, max_len)

    show_info(f"Generating audio for {len(gen_text_batches)} batches of text with max length {max_len}...")
    
    final_wave, final_sample_rate, combined_spectrogram = next(
        infer_batch_process(
            (audio, sr),
            ref_text,
            gen_text_batches,
            model,
            vocoder,
            cross_fade_duration=cross_fade_duration,
            nfe_step=nfe_step,
            speed=speed
        )
    )

    if remove_silence:
        with tempfile.NamedTemporaryFile(suffix=".wav", **tempfile_kwargs) as f:
            temp_path = f.name
        try:
            sf.write(temp_path, final_wave, final_sample_rate)
            remove_silence_for_generated_wav(f.name)
            final_wave, _ = torchaudio.load(f.name)
        finally:
            os.unlink(temp_path)
        final_wave = final_wave.squeeze().cpu().numpy()

    # Save the generated spectrogram
    # Not implemented in this function, but can be added if needed

    return (final_sample_rate, final_wave), None, ref_text, used_seed

def infer_from_text(
    ref_audio_input,
    ref_text_input,
    gen_text_input,
    remove_silence,
    randomize_seed,
    seed_input,
    cross_fade_duration=0.15,
    nfe_step=32,
    speed=1,
    show_info=print
):
    """
    Generate audio from text using the F5 TTS model with specified parameters.
    Args:
        ref_audio_input (str): Path to the reference audio file.
        ref_text_input (str): Reference text for the audio.
        gen_text_input (str): Text to generate audio for.
        remove_silence (bool): Whether to remove silence from the generated audio.
        randomize_seed (bool): Whether to randomize the seed.
        seed_input (int): Seed value if not randomizing.
        cross_fade_duration (float): Duration of cross-fade in seconds.
        nfe_step (int): Number of function evaluations per step.
        speed (float): Speed factor for the generated audio.
        show_info (callable): Function to display information.
    Returns:
        tuple: Contains the sample rate, generated audio waveform, reference text, and used seed.
    """
    if randomize_seed:
        seed = np.random.randint(0, 2**31 - 1)
    else:
        seed = seed_input

    model = ema_model
    return infer(
        ref_audio_orig=ref_audio_input,
        ref_text=ref_text_input,
        gen_text=gen_text_input,
        model=model,
        remove_silence=remove_silence,
        seed=seed,
        cross_fade_duration=cross_fade_duration,
        nfe_step=nfe_step,
        speed=speed,
        show_info=show_info
    )







