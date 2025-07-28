# Contains a class that provides methods for converting raw text to a normalized form 
# with stress marks. It uses Textprocessor in utils.processor to read raw text from a file, 
# split it into chunks, and process them automatically. The list of chunks is saved in a text file 
# for subsequent manual revision.
import os
# import sys

# # Add the project root to the Python path
# project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# sys.path.append(project_root)

from processor import TextProcessor


class TextPreparator:
    """
    Provides methods for converting raw text to a normalized, stressed form.
    """

    def __init__(self, log_dir: str = "logs", replacement_dict_path: str = None):
        """
        Initializes the TextPreparator.

        Args:
            log_dir (str, optional): Directory for logs. Defaults to "logs".
            replacement_dict_path (str, optional): Path to the replacement dictionary file. Defaults to None.
        """
        print("Initializing TextPreparator...")
        self.processor = TextProcessor(log_dir=log_dir)
        self.replacement_dict = self._load_replacement_dict(replacement_dict_path)

    def _load_replacement_dict(self, file_path: str) -> dict:
        """
        Loads a replacement dictionary from a file.

        Args:
            file_path (str): Path to the dictionary file.

        Returns:
            dict: The replacement dictionary.
        """
        if file_path and os.path.exists(file_path):
            # Placeholder for loading the dictionary
            print(f"Loading replacement dictionary from {file_path}")
            return {}
        return {}

    def _apply_replacements(self, chunks: list[str]) -> list[str]:
        """
        Applies replacements to the text chunks.

        Args:
            chunks (list[str]): List of text chunks.

        Returns:
            list[str]: List of text chunks with replacements applied.
        """
        if not self.replacement_dict:
            return chunks

        # Placeholder for applying replacements
        print("Applying replacements...")
        return chunks

    def process_and_save(self, input_file: str, max_length: int = 140):
        """
        Processes a raw text file and saves the stressed chunks to a new file.

        Args:
            input_file (str): Path to the input raw text file.
            max_length (int, optional): Maximum length of a chunk. Defaults to 140.
        """
        input_file_name = os.path.basename(input_file)
        base, ext = os.path.splitext(input_file_name)
        output_path = '/home/alexpo/tts_ru/f5-book/processed'
        if not os.path.exists(output_path):
            os.makedirs(output_path)
        output_file = os.path.join(output_path, f"{base}_prep{ext}")

        print(f"Processing {input_file}...")
        stressed_chunks = self.processor.process_file(input_file, max_length=max_length)

        if stressed_chunks:
            stressed_chunks = self._apply_replacements(stressed_chunks)
            with open(output_file, 'w', encoding='utf-8') as f:
                for chunk in stressed_chunks:
                    f.write(chunk + '\n')
            print(f"Stressed chunks saved to {output_file}")
        else:
            print("No chunks were generated.")


if __name__ == '__main__':
    # Example usage:
    preparator = TextPreparator()
    preparator.process_and_save("input/test.txt", max_length=156)
