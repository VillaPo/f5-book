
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
    load_model as f5_load_model,
    load_vocoder as f5_load_vocoder,
    preprocess_ref_audio_text,
    remove_silence_for_generated_wav,
    # save_spectrogram,
    tempfile_kwargs,
)
from f5_tts.model import DiT
from text.processor import TextProcessor

class TTSInference:
    DEFAULT_TTS_MODEL_CFG = [
        "/home/alexpo/tts_ru/f5-book/F5-TTS/ckpts/F5TTS_v2/model_last_inference.safetensors",
        "/home/alexpo/tts_ru/f5-book/F5-TTS/ckpts/F5TTS_v2/vocab.txt",
        json.dumps(dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)),
    ]

    def __init__(self, text_processor_log_dir: str = "/home/alexpo/tts_ru/f5-book/logs"):
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"TTSInference using device: {self.device}")

        self.text_processor = TextProcessor(log_dir=text_processor_log_dir)
        print("TextProcessor initialized.")

        self.vocoder = self._load_vocoder()
        print("Vocoder loaded.")

        self.tts_model = self._load_tts_model()
        print("TTS model loaded.")

    def _load_vocoder(self):
        return f5_load_vocoder(device=self.device)

    def _load_tts_model(self):
        ckpt_path = str(cached_path(self.DEFAULT_TTS_MODEL_CFG[0]))
        vocab_path = str(cached_path(self.DEFAULT_TTS_MODEL_CFG[1]))
        model_cfg = json.loads(self.DEFAULT_TTS_MODEL_CFG[2])
        return f5_load_model(DiT, model_cfg, ckpt_path, vocab_file=vocab_path, device=self.device)

    @lru_cache(maxsize=1000)
    def _perform_inference_core(
        self,
        ref_audio_orig_path: str,
        ref_text: str,
        gen_text_input: str,
        remove_silence: bool,
        seed: int,
        cross_fade_duration: float,
        nfe_step: int,
        speed: float,
        max_segment_len: int,
        preprocessed_batches: str = None
    ):
        torch.manual_seed(seed)
        
        _processed_ref_audio, processed_ref_text = preprocess_ref_audio_text(ref_audio_orig_path, ref_text, show_info=print)
        audio, sr = torchaudio.load(_processed_ref_audio)

        if preprocessed_batches:
            gen_text_batches_list = preprocessed_batches.split('\n')
        else:
            effective_max_len = int(max_segment_len * speed)
            gen_text_batches_list = self.text_processor.process_text(gen_text_input, effective_max_len)

        if not gen_text_batches_list:
            raise ValueError(f"Text processing of '{gen_text_input[:50]}...' resulted in no batches.")

        print(f"Core inference: {len(gen_text_batches_list)} batches, seed {seed}, speed {speed}, max_len {max_segment_len}")
        final_wave, final_sample_rate, _ = next(
            infer_batch_process(
                (audio, sr),
                processed_ref_text,
                gen_text_batches_list,
                self.tts_model,
                self.vocoder,
                cross_fade_duration=cross_fade_duration,
                nfe_step=nfe_step,
                speed=speed,
                device=self.device
            )
        )

        if remove_silence:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False, **tempfile_kwargs) as f:
                temp_path = f.name
            try:
                sf.write(temp_path, final_wave, final_sample_rate)
                remove_silence_for_generated_wav(temp_path)
                final_wave_tensor, _ = torchaudio.load(temp_path)
                final_wave = final_wave_tensor.squeeze().cpu().numpy()
            finally:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
        
        return (final_sample_rate, final_wave), processed_ref_text

    def infer_from_preprocessed_file(
        self,
        ref_audio_input_path: str,
        ref_text_input: str,
        preprocessed_text_path: str,
        remove_silence: bool,
        randomize_seed: bool,
        seed_input: int,
        speed: float = 1.0,
        cross_fade_duration: float = 0.0,
        nfe_step: int = 32,
        show_info: callable = print
    ):
        if not os.path.exists(ref_audio_input_path):
            show_info(f"Error: Reference audio file not found at {ref_audio_input_path}")
            return None, ref_text_input, seed_input

        if not os.path.exists(preprocessed_text_path):
            show_info(f"Error: Preprocessed text file not found at {preprocessed_text_path}")
            return None, ref_text_input, seed_input

        if randomize_seed:
            current_seed = np.random.randint(0, 2**31 - 1)
        else:
            current_seed = seed_input
            if not (0 <= current_seed <= 2**31 - 1):
                show_info(f"Warning: Provided seed {current_seed} is out of range [0, 2**31 - 1]. Using random seed instead.")
                current_seed = np.random.randint(0, 2**31 - 1)

        with open(preprocessed_text_path, 'r', encoding='utf-8') as f:
            preprocessed_batches = f.read().strip()

        if not preprocessed_batches:
            show_info("Error: Preprocessed text file is empty or contains only whitespace.")
            return None, ref_text_input, current_seed

        show_info(f"Using seed: {current_seed}. Preparing to generate audio from preprocessed text...")

        try:
            audio_data_tuple, processed_ref_text = self._perform_inference_core(
                ref_audio_orig_path=ref_audio_input_path,
                ref_text=ref_text_input,
                gen_text_input="",  # Not used, but required by the function signature
                remove_silence=remove_silence,
                seed=current_seed,
                cross_fade_duration=cross_fade_duration,
                nfe_step=nfe_step,
                speed=speed,
                max_segment_len=0, # Not used, but required by the function signature
                preprocessed_batches=preprocessed_batches
            )
            return audio_data_tuple, processed_ref_text, current_seed
        except ValueError as ve:
            show_info(f"Error during core inference preparation: {ve}")
            return None, ref_text_input, current_seed
        except Exception as e:
            show_info(f"Unexpected error during inference: {e}")
            import traceback
            traceback.print_exc()
            return None, ref_text_input, current_seed
        
    def infer_from_preprocessed_text(
    self,
    ref_audio_input_path: str,
    ref_text_input: str,
    preprocessed_text: str,
    remove_silence: bool,
    randomize_seed: bool,
    seed_input: int,
    speed: float = 1.0,
    cross_fade_duration: float = 0.0,
    nfe_step: int = 32,
    show_info: callable = print
):
        if randomize_seed:
            current_seed = np.random.randint(0, 2**31 - 1)
        else:
            current_seed = seed_input
            if not (0 <= current_seed <= 2**31 - 1):
                show_info(f"Warning: Provided seed {current_seed} is out of range [0, 2**31 - 1]. Using random seed instead.")
                current_seed = np.random.randint(0, 2**31 - 1)
        
        if not preprocessed_text.strip():
            show_info("Error: Preprocessed text is empty or contains only whitespace.")
            return None, ref_text_input, current_seed

        show_info(f"Using seed: {current_seed}. Preparing to generate audio from preprocessed text...")

        try:
            audio_data_tuple, processed_ref_text = self._perform_inference_core(
                ref_audio_orig_path=ref_audio_input_path,
                ref_text=ref_text_input,
                gen_text_input="",  # Not used, but required by the function signature
                remove_silence=remove_silence,
                seed=current_seed,
                cross_fade_duration=cross_fade_duration,
                nfe_step=nfe_step,
                speed=speed,
                max_segment_len=0, # Not used, but required by the function signature
                preprocessed_batches=preprocessed_text
            )
            return audio_data_tuple, processed_ref_text, current_seed
        except ValueError as ve:
            show_info(f"Error during core inference preparation: {ve}")
            return None, ref_text_input, current_seed
        except Exception as e:
            show_info(f"Unexpected error during inference: {e}")
            import traceback
            traceback.print_exc()
            return None, ref_text_input, current_seed

    def infer_from_text(
        self,
        ref_audio_input_path: str,
        ref_text_input: str,
        gen_text_input: str,
        remove_silence: bool,
        randomize_seed: bool,
        seed_input: int,
        speed: float = 1.0,
        cross_fade_duration: float = 0.0, # was 0.15
        nfe_step: int = 32,
        max_segment_len: int = 160,
        show_info: callable = print
    ):
        """
        Generate audio from text using the F5 TTS model with specified parameters.
        Args:
            ref_audio_input_path (str): Path to the reference audio file.
            ref_text_input (str): Reference text for the audio. If empty, it will be transcribed.
            gen_text_input (str): Text to generate audio for.
            remove_silence (bool): Whether to remove silence from the generated audio.
            randomize_seed (bool): Whether to randomize the seed.
            seed_input (int): Seed value if not randomizing.
            speed (float): Speed factor for the generated audio.
            cross_fade_duration (float): Duration of cross-fade in seconds.
            nfe_step (int): Number of function evaluations per step.
            max_segment_len (int): Max length for text segments before accentuation.
            show_info (callable): Function to display information.
        Returns:
            tuple: Contains ((sample_rate, waveform_data), processed_ref_text, used_seed)
                   or (None, ref_text_input, seed_input) on error.
        """
        if not os.path.exists(ref_audio_input_path):
            show_info(f"Error: Reference audio file not found at {ref_audio_input_path}")
            return None, ref_text_input, seed_input

        if randomize_seed:
            current_seed = np.random.randint(0, 2**31 - 1)
        else:
            current_seed = seed_input
            if not (0 <= current_seed <= 2**31 - 1):
                show_info(f"Warning: Provided seed {current_seed} is out of range [0, 2**31 - 1]. Using random seed instead.")
                current_seed = np.random.randint(0, 2**31 - 1)
        
        if not gen_text_input.strip():
            show_info("Error: Generation text input is empty.")
            return None, ref_text_input, current_seed

        show_info(f"Using seed: {current_seed}. Preparing to generate audio for text with max segment length {max_segment_len}...")

        try:
            audio_data_tuple, processed_ref_text = self._perform_inference_core(
                ref_audio_orig_path=ref_audio_input_path,
                ref_text=ref_text_input,
                gen_text_input=gen_text_input,
                remove_silence=remove_silence,
                seed=current_seed,
                cross_fade_duration=cross_fade_duration,
                nfe_step=nfe_step,
                speed=speed,
                max_segment_len=max_segment_len
            )
            return audio_data_tuple, processed_ref_text, current_seed
        except ValueError as ve:
            show_info(f"Error during core inference preparation: {ve}")
            return None, ref_text_input, current_seed
        except Exception as e:
            show_info(f"Unexpected error during inference: {e}")
            import traceback
            traceback.print_exc()
            return None, ref_text_input, current_seed
