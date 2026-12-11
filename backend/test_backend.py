import os
import wave
import struct
import shutil
import unittest

from backend.tagger import read_tags, write_tags, extract_cover, _parse_pair_tag
from backend.converter import transcode_audio
from backend.main import app
from fastapi.testclient import TestClient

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

    def test_03_parse_pair_tag_and_none_int_values(self):
        """Verify _parse_pair_tag handles track/disc ratios and write_tags accepts None/int values."""
        self.assertEqual(_parse_pair_tag("01/12"), (1, 12))
        self.assertEqual(_parse_pair_tag("3"), (3, 0))
        self.assertEqual(_parse_pair_tag(3), (3, 0))
        self.assertEqual(_parse_pair_tag(""), (0, 0))
        self.assertEqual(_parse_pair_tag(None), (0, 0))

        wav_path = os.path.join(TEST_DIR, "none_int_test.wav")
        create_mock_wav(wav_path)
        success = write_tags(wav_path, {
            "title": "Clean Song",
            "artist": "Test Artist",
            "album": None,
            "album_artist": None,
            "year": 2024,
            "track_number": "02/10",
            "disc_number": 1,
            "genre": None,
            "lyrics": None,
            "synced_lyrics": None,
        })
        self.assertTrue(success)
        meta = read_tags(wav_path)
        self.assertEqual(meta["title"], "Clean Song")
        self.assertEqual(meta["year"], "2024")
        self.assertEqual(meta["track_number"], "02/10")

    def test_04_write_tags_case_only_rename_and_batch_endpoint(self):
        """Verify case-only rename on Windows preserves the file and batch-write-tags isolates errors."""
        client = TestClient(app)

        # Case-only rename test
        case_dir = os.path.join(TEST_DIR, "case_test")
        os.makedirs(case_dir, exist_ok=True)
        case_src = os.path.join(case_dir, "artist - song.wav")
        create_mock_wav(case_src)

        resp = client.post("/api/write-tags", json={
            "file_path": case_src,
            "metadata": {"title": "Song", "artist": "Artist"},
            "organize": True,
            "organize_pattern": "{artist} - {title}",
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        expected_dst = os.path.abspath(os.path.join(case_dir, "Artist - Song.wav"))
        self.assertTrue(os.path.exists(expected_dst), "Case-only renamed file must still exist on disk")

        # Batch write tags test with two valid files and one invalid path
        batch_dir = os.path.join(TEST_DIR, "batch_test")
        os.makedirs(batch_dir, exist_ok=True)
        song1 = os.path.join(batch_dir, "track1.wav")
        song2 = os.path.join(batch_dir, "track2.wav")
        create_mock_wav(song1)
        create_mock_wav(song2)

        batch_resp = client.post("/api/batch-write-tags", json={
            "items": [
                {
                    "file_path": song1,
                    "metadata": {"title": "First Track", "artist": "Alpha", "year": 2023, "track_number": "01/02"},
                    "organize": True,
                    "organize_pattern": "{artist} - {title}",
                },
                {
                    "file_path": os.path.join(batch_dir, "missing.wav"),
                    "metadata": {"title": "Missing", "artist": "Nobody"},
                    "organize": True,
                    "organize_pattern": "{artist} - {title}",
                },
                {
                    "file_path": song2,
                    "metadata": {"title": "Second Track", "artist": "Beta", "year": None},
                    "organize": True,
                    "organize_pattern": "{artist} - {title}",
                },
            ]
        })
        self.assertEqual(batch_resp.status_code, 200)
        bdata = batch_resp.json()
        self.assertFalse(bdata["success"])
        self.assertEqual(bdata["succeeded"], 2)
        self.assertEqual(bdata["failed"], 1)
        self.assertTrue(os.path.exists(os.path.join(batch_dir, "Alpha - First Track.wav")))
        self.assertTrue(os.path.exists(os.path.join(batch_dir, "Beta - Second Track.wav")))

if __name__ == "__main__":
    unittest.main()
