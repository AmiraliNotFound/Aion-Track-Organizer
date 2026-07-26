import os
import wave
import struct
import shutil
import unittest

from backend.tagger import read_tags, write_tags, extract_cover
from backend.converter import transcode_audio

TEST_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tests")
MOCK_WAV = os.path.join(TEST_DIR, "mock_song.wav")
MOCK_MP3_TARGET = os.path.join(TEST_DIR, "mock_song.mp3")

def create_mock_wav(path):
    """
    Creates a 1-second silent WAV file.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(44100)
        # Write 1 second of silence (44100 samples)
        for _ in range(44100):
            data = struct.pack("<h", 0)
            wav.writeframesraw(data)

class TestAudioBackend(unittest.TestCase):
    
    @classmethod
    def setUpClass(cls):
        # Create test directory and generate mock WAV
        create_mock_wav(MOCK_WAV)
        
    @classmethod
    def tearDownClass(cls):
        # Clean up test directory
        if os.path.exists(TEST_DIR):
            shutil.rmtree(TEST_DIR)

    def test_01_write_and_read_tags(self):
        """
        Verify that we can write metadata tags to WAV and read them back correctly.
        """
        tags_to_write = {
            "title": "Test Title",
            "artist": "Test Artist",
            "album": "Test Album",
            "album_artist": "Test Album Artist",
            "year": "2026",
            "track_number": "3",
            "disc_number": "1",
            "genre": "Synthwave",
            "lyrics": "This is a plain lyrics text for testing.",
            "synced_lyrics": "[00:00.00]First line of synced lyric\n[00:01.00]Second line of synced lyric"
        }
        
        # Test cover art image bytes
        mock_cover_bytes = b"MOCK_IMAGE_DATA_12345"
        mock_cover_mime = "image/jpeg"
        
        # Write tags to WAV
        success = write_tags(MOCK_WAV, tags_to_write, mock_cover_bytes, mock_cover_mime)
        self.assertTrue(success, "Failed to write tags to WAV file")
        
        # Read tags back
        read_metadata = read_tags(MOCK_WAV)
        self.assertIsNotNone(read_metadata)
        
        # Verify tag fields
        self.assertEqual(read_metadata["title"], tags_to_write["title"])
        self.assertEqual(read_metadata["artist"], tags_to_write["artist"])
        self.assertEqual(read_metadata["album"], tags_to_write["album"])
        self.assertEqual(read_metadata["album_artist"], tags_to_write["album_artist"])
        self.assertEqual(read_metadata["year"], tags_to_write["year"])
        self.assertEqual(read_metadata["track_number"], tags_to_write["track_number"])
        self.assertEqual(read_metadata["genre"], tags_to_write["genre"])
        self.assertEqual(read_metadata["lyrics"], tags_to_write["lyrics"])
        
        # Synced lyrics line comparison (timestamp centiseconds representation might vary slightly, but structure should match)
        self.assertIn("First line", read_metadata["synced_lyrics"])
        self.assertIn("Second line", read_metadata["synced_lyrics"])
        
        # Verify cover art presence
        self.assertTrue(read_metadata["has_cover"])
        
        # Extract cover art and compare bytes
        extracted_bytes, extracted_mime = extract_cover(MOCK_WAV)
        self.assertEqual(extracted_bytes, mock_cover_bytes)
        self.assertEqual(extracted_mime, mock_cover_mime)

    def test_02_transcoding(self):
        """
        Verify that we can convert WAV to MP3 and that metadata is copied.
        """
        # Ensure mock song exists and has tags from test_01
        self.assertTrue(os.path.exists(MOCK_WAV))
        
        # Transcode WAV to MP3
        success, result_path = transcode_audio(MOCK_WAV, "mp3", bitrate="320k", delete_source=False)
        self.assertTrue(success, f"Transcoding failed: {result_path}")
        self.assertTrue(os.path.exists(result_path))
        
        # Verify tags in MP3 target
        mp3_tags = read_tags(result_path)
        self.assertIsNotNone(mp3_tags)
        
        # Check title, artist, and cover art presence
        self.assertEqual(mp3_tags["title"], "Test Title")
        self.assertEqual(mp3_tags["artist"], "Test Artist")
        self.assertTrue(mp3_tags["has_cover"])
        
        # Clean up output MP3
        if os.path.exists(result_path):
            os.remove(result_path)

if __name__ == "__main__":
    unittest.main()
