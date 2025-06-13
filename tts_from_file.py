import argparse
import os
import soundfile as sf
from pydub import AudioSegment
import numpy as np

from utils.model_inference import TTSInference

def main():
    """
    Synthesizes speech from a text file using a reference voice and saves it as an MP3 file.
    Reads input file name, reference file name, output file name, and bitrate from command line arguments.
    """
    parser = argparse.ArgumentParser(description="Synthesize speech from a text file using a reference voice.")
    parser.add_argument(
        "--input_name",
        type=str,
        required=True,
        help="Name of the input text file (without .txt extension) in the 'input/' directory."
    )
    parser.add_argument(
        "--reference_name",
        type=str,
        required=True,
        help="Name of the reference audio file in the 'references/' directory."
    )
    parser.add_argument(
        "--ref_audio_ext",
        type=str,
        default="wav",
        help="Extension of the reference audio file (e.g., 'wav', 'mp3'). Default is 'wav'."
    )
    parser.add_argument(
        "--output_name",
        type=str,
        required=True,
        help="Name for the output MP3 audio file (without .mp3 extension) in the 'output/' directory."
    )
    parser.add_argument(
        "--bitrate",
        type=int,
        default=128,
        help="Output MP3 bitrate in kbps (e.g., 128, 192, 320). Default is 128."
    )
    parser.add_argument(
        "--remove_silence",
        action='store_true',
        help="Remove silence from the generated audio. Default is False (not removed unless specified)."
    )
    parser.add_argument(
        "--no_remove_silence",
        action='store_false',
        dest='remove_silence',
        help="Explicitly do not remove silence from the generated audio."
    )
    parser.set_defaults(remove_silence=False) # Default behavior

    parser.add_argument(
        "--randomize_seed",
        action='store_true',
        help="Randomize the seed for generation. Overrides --seed if set. Default is False (use specified seed)."
    )
    parser.add_argument(
        "--no_randomize_seed",
        action='store_false',
        dest='randomize_seed',
        help="Explicitly do not randomize seed, use the value from --seed."
    )
    parser.set_defaults(randomize_seed=False) # Default behavior

    parser.add_argument(
        "--max_segment_len",
        type=int,
        default=150,
        help="Maximum length for text segments before accentuation. Default is 150."
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Seed for reproducibility if --randomize_seed is not used. Default is 42."
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="Speed factor for the generated audio. Default is 1.0."
    )

    args = parser.parse_args()

    input_dir = "input"
    references_dir = "references"
    output_dir = "output"

    # Create directories if they don't exist
    os.makedirs(input_dir, exist_ok=True)
    os.makedirs(references_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    input_file_path = os.path.join(input_dir, args.input_name + ".txt")
    reference_audio_path = os.path.join(references_dir, args.reference_name + "." + args.ref_audio_ext)
    reference_text_path = os.path.join(references_dir, args.reference_name + ".txt")
    output_file_path = os.path.join(output_dir, args.output_name + ".mp3")

    # Read text to synthesize
    try:
        with open(input_file_path, 'r', encoding='utf-8') as f:
            text_to_synthesize = f.read()
        if not text_to_synthesize.strip():
            print(f"Error: Input file {input_file_path} is empty or contains only whitespace.")
            return
    except FileNotFoundError:
        print(f"Error: Input text file not found at {input_file_path}")
        return
    except Exception as e:
        print(f"Error reading input file {input_file_path}: {e}")
        return

    # Read reference text
    try:
        with open(reference_text_path, 'r', encoding='utf-8') as f:
            reference_text_content = f.read()
        if not reference_text_content.strip():
            print(f"Error: Reference text file {reference_text_path} is empty or contains only whitespace.")
            return
    except FileNotFoundError:
        print(f"Error: Reference text file not found at {reference_text_path}")
        return
    except Exception as e:
        print(f"Error reading reference text file {reference_text_path}: {e}")
        return

    # Check if reference audio file exists
    if not os.path.exists(reference_audio_path):
        print(f"Error: Reference audio file not found at {reference_audio_path}")
        return
    
    # Initialize the TTS inference engine
    try:
        print("Initializing TTSInference engine...")
        tts_engine = TTSInference()
        print("TTSInference engine initialized successfully.")
    except Exception as e:
        print(f"Fatal Error: Could not initialize TTSInference engine: {e}")
        import traceback
        traceback.print_exc()
        return
    
    print(f"Synthesizing speech for text from '{input_file_path}'...")
    print(f"Using reference audio: '{reference_audio_path}'")
    print(f"Using reference text from: '{reference_text_path}'")
    print(f"Output will be saved to '{output_file_path}' with bitrate {args.bitrate} kbps.")

    # Call the inference function from utils.model_inference
    try:
        print("Starting speech synthesis...")
        audio_data_tuple, _, used_seed_value = tts_engine.infer_from_text(
            ref_audio_input_path=reference_audio_path,
            ref_text_input=reference_text_content,
            gen_text_input=text_to_synthesize,
            remove_silence=args.remove_silence,
            randomize_seed=args.randomize_seed,
            seed_input=args.seed,
            speed=args.speed,
            show_info=print
        )

        sample_rate, waveform_data = audio_data_tuple

        if not isinstance(waveform_data, np.ndarray) or waveform_data.size == 0:
            print("Error: Inference did not return valid audio data.")
            return

        print(f"Synthesis complete. Used seed: {used_seed_value}. Saving to MP3...")

        # Save the waveform as a temporary WAV file, then convert to MP3
        temp_wav_filename = args.output_name + "_temp.wav"
        temp_wav_path = os.path.join(output_dir, temp_wav_filename)
        sf.write(temp_wav_path, waveform_data, sample_rate)

        audio_segment = AudioSegment.from_wav(temp_wav_path)
        audio_segment.export(output_file_path, format="mp3", bitrate=f"{args.bitrate}k")

        os.remove(temp_wav_path) # Clean up temporary WAV file
        print(f"Successfully saved synthesized audio to {output_file_path}")

    except Exception as e:
        print(f"Error during speech synthesis: {e}")
        import traceback
        traceback.print_exc()
        return

if __name__ == "__main__":
    main()