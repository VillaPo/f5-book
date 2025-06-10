from text.processor import TextProcessor

if __name__ == "__main__":
    
    processor = TextProcessor()

    segments = processor.process_file("input/test.txt")
    print(f"Processed {len(segments)} segments.")
