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

    def test_05_providers_status_and_scan_mtime(self):
        """Verify /api/providers/status returns provider readiness without secrets and /api/scan includes mtime."""
        client = TestClient(app)

        resp = client.get("/api/providers/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        providers = {p["id"]: p for p in data["providers"]}
        expected_ids = {
            "acoustid", "musicbrainz", "itunes", "spotify", "vgmdb",
            "theaudiodb", "lastfm", "discogs", "coverartarchive",
            "gemini_referee", "lrclib", "genius", "gemini_final_aggregator",
        }
        self.assertEqual(set(providers.keys()), expected_ids)
        allowed_statuses = {"ready", "public_fallback", "missing_key", "missing_binary"}
        for p in providers.values():
            self.assertIn(p["status"], allowed_statuses)
            self.assertNotIn("api_key", p)
            self.assertNotIn("secret", p)

        scan_dir = os.path.join(TEST_DIR, "scan_test")
        os.makedirs(scan_dir, exist_ok=True)
        create_mock_wav(os.path.join(scan_dir, "scan_song.wav"))
        scan_resp = client.get("/api/scan", params={"path": scan_dir})
        self.assertEqual(scan_resp.status_code, 200)
        scan_data = scan_resp.json()
        self.assertTrue(scan_data["success"])
        self.assertEqual(len(scan_data["files"]), 1)
        self.assertIn("mtime", scan_data["files"][0])
        self.assertIsInstance(scan_data["files"][0]["mtime"], float)

    def test_06_audio_stream_endpoint(self):
        """Verify /api/audio streams supported audio files and rejects non-audio files."""
        client = TestClient(app)

        wav_path = os.path.join(TEST_DIR, "stream_test.wav")
        create_mock_wav(wav_path)
        resp = client.get("/api/audio", params={"path": wav_path})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.headers.get("content-type", "").startswith("audio/wav"))
        self.assertGreater(len(resp.content), 44)

        env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".env.example"))
        bad_resp = client.get("/api/audio", params={"path": env_path})
        self.assertEqual(bad_resp.status_code, 400)

    def test_07_delete_files_endpoint(self):
        """Verify /api/delete-files removes audio files + sidecar .lrc and blocks non-audio files."""
        client = TestClient(app)

        del_dir = os.path.join(TEST_DIR, "delete_test")
        os.makedirs(del_dir, exist_ok=True)
        wav_path = os.path.join(del_dir, "to_delete.wav")
        lrc_path = os.path.join(del_dir, "to_delete.lrc")
        create_mock_wav(wav_path)
        with open(lrc_path, "w", encoding="utf-8") as f:
            f.write("[00:01.00]test")

        env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".env.example"))
        resp = client.post("/api/delete-files", json={"file_paths": [wav_path, env_path]})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertFalse(data["success"])
        self.assertEqual(len(data["deleted"]), 1)
        self.assertEqual(len(data["failed"]), 1)
        self.assertFalse(os.path.exists(wav_path))
        self.assertFalse(os.path.exists(lrc_path))
        self.assertTrue(os.path.exists(env_path))

    def test_08_find_duplicates_and_default_gemini_models(self):
        """Verify /api/find-duplicates detects exact & tag duplicates and DEFAULT_GEMINI_MODELS uses 3.8/3.5/lite."""
        from backend.apis import DEFAULT_GEMINI_MODELS

        self.assertIn("models/gemini-3.8-flash", DEFAULT_GEMINI_MODELS)
        self.assertIn("models/gemini-3.5-flash", DEFAULT_GEMINI_MODELS)
        self.assertIn("models/gemini-3.5-flash-lite", DEFAULT_GEMINI_MODELS)

        client = TestClient(app)
        dup_dir = os.path.join(TEST_DIR, "dup_test")
        os.makedirs(dup_dir, exist_ok=True)

        exact_a = os.path.join(dup_dir, "song.wav")
        exact_b = os.path.join(dup_dir, "song (1).wav")
        create_mock_wav(exact_a)
        shutil.copyfile(exact_a, exact_b)

        tag_a = os.path.join(dup_dir, "alpha.wav")
        tag_b = os.path.join(dup_dir, "beta.wav")
        create_mock_wav(tag_a)
        create_mock_wav(tag_b)
        write_tags(tag_a, {"title": "Shared Song", "artist": "Shared Artist", "album": "One"})
        write_tags(tag_b, {"title": "Shared Song", "artist": "Shared Artist", "album": "Two", "lyrics": "Extra lyrics"})

        resp = client.post("/api/find-duplicates", json={
            "file_paths": [exact_a, exact_b, tag_a, tag_b]
        })
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["groups"]), 2)
        self.assertEqual(data["duplicate_count"], 2)
        for group in data["groups"]:
            keeps = [f for f in group["files"] if f["recommended_keep"]]
            self.assertEqual(len(keeps), 1)
        exact_group = next(g for g in data["groups"] if g["reason"] == "Exact identical file")
        self.assertEqual(exact_group["keep_path"], os.path.abspath(exact_a))

    def test_09_manual_filename_rename_and_metadata_hints(self):
        """Verify explicit new_file_name rename on /api/write-tags and metadata_hints on /api/identify."""
        client = TestClient(app)

        ren_dir = os.path.join(TEST_DIR, "rename_test")
        os.makedirs(ren_dir, exist_ok=True)
        src_wav = os.path.join(ren_dir, "old_name.wav")
        create_mock_wav(src_wav)

        # Test metadata_hints + skip_acoustid with empty pipeline
        id_resp = client.post("/api/identify", json={
            "file_path": src_wav,
            "pipeline": [],
            "skip_acoustid": True,
            "metadata_hints": {
                "title": "Hand Edited Title",
                "artist": "Hand Edited Artist",
                "album": "Custom Album",
            },
        })
        self.assertEqual(id_resp.status_code, 200)
        id_data = id_resp.json()
        self.assertTrue(id_data["success"])
        self.assertEqual(id_data["metadata"]["title"], "Hand Edited Title")
        self.assertEqual(id_data["metadata"]["artist"], "Hand Edited Artist")
        self.assertEqual(id_data["metadata"]["album"], "Custom Album")

        # Test explicit new_file_name (including invalid chars stripped & extension normalized)
        wr_resp = client.post("/api/write-tags", json={
            "file_path": src_wav,
            "metadata": {"title": "Hand Edited Title", "artist": "Hand Edited Artist"},
            "new_file_name": "My: Custom? Track Name.wav",
        })
        self.assertEqual(wr_resp.status_code, 200)
        wr_data = wr_resp.json()
        self.assertTrue(wr_data["success"])
        self.assertTrue(wr_data["moved"])
        expected_path = os.path.abspath(os.path.join(ren_dir, "My Custom Track Name.wav"))
        self.assertEqual(os.path.abspath(wr_data["saved_path"]), expected_path)
        self.assertTrue(os.path.exists(expected_path))
        self.assertFalse(os.path.exists(src_wav))

    def test_10_strip_links_and_persian_to_english(self):
        """Verify links/domains are stripped across tags/lyrics and Persian filenames become clean ASCII English."""
        from backend.apis import strip_links_and_domains, persian_to_english
        from backend.main import clean_filename_segment

        self.assertEqual(strip_links_and_domains("My Song [Music-fa.com]"), "My Song")
        self.assertEqual(strip_links_and_domains("Track - Nex1Music.ir"), "Track")
        self.assertEqual(strip_links_and_domains("https://something.com/track Artist (www.site.ir)"), "Artist")
        self.assertEqual(strip_links_and_domains("Download at somethingelse.ir"), "Download at")
        self.assertEqual(
            strip_links_and_domains("[00:12.34]First line\nsomethingelse.ir\n[00:18.50]Second line", preserve_newlines=True),
            "[00:12.34]First line\n[00:18.50]Second line",
        )

        converted = persian_to_english("سلام تهران ۱۴۰۳")
        self.assertTrue(converted.isascii())
        self.assertIn("1403", converted)
        self.assertNotIn("س", converted)

        seg = clean_filename_segment("شادمهر عقیلی - آهنگ جدید [Nex1Music.ir]")
        self.assertTrue(seg.isascii())
        self.assertNotIn(".ir", seg.lower())
        self.assertNotIn("nex1music", seg.lower())

        client = TestClient(app)
        fa_dir = os.path.join(TEST_DIR, "fa_test")
        os.makedirs(fa_dir, exist_ok=True)
        src_wav = os.path.join(fa_dir, "raw.wav")
        create_mock_wav(src_wav)

        wr_resp = client.post("/api/write-tags", json={
            "file_path": src_wav,
            "metadata": {
                "title": "بهار [RadioJavan.com]",
                "artist": "امیر - something.ir",
                "album": "Test (www.example.com)",
                "lyrics": "Line one\nhttps://spam.ir/lyrics\nLine two",
            },
            "new_file_name": "امیر - بهار [somethingelse.ir].wav",
        })
        self.assertEqual(wr_resp.status_code, 200)
        wr_data = wr_resp.json()
        self.assertTrue(wr_data["success"])
        saved_path = wr_data["saved_path"]
        saved_name = os.path.basename(saved_path)
        self.assertTrue(saved_name.isascii(), f"Filename must be ASCII English: {saved_name}")
        self.assertNotIn(".ir", saved_name.lower())
        self.assertTrue(os.path.exists(saved_path))

        tags = read_tags(saved_path)
        self.assertNotIn("RadioJavan.com", tags["title"])
        self.assertNotIn("something.ir", tags["artist"])
        self.assertNotIn("example.com", tags["album"])
        self.assertNotIn("spam.ir", tags["lyrics"])

    def test_11_gemini_parsing_sanitization_and_identify_flow(self):
        """Verify resilient Gemini JSON parsing, null/handle sanitization, title case preservation, and identify integration."""
        from unittest.mock import patch
        from backend.apis import (
            _parse_gemini_json_object,
            _sanitize_gemini_metadata,
            standardize_title_case,
            gemini_final_aggregator,
        )

        # Markdown-fenced JSON & single-element list unwrapping
        fenced = '```json\n[{"title": "Tazegia", "artist": "Sami Beigi", "year": null}]\n```'
        parsed = _parse_gemini_json_object(fenced)
        self.assertEqual(parsed["title"], "Tazegia")
        self.assertEqual(parsed["artist"], "Sami Beigi")

        # Sanitization strips None/"None"/"N/A", Telegram handles, domains, and bad URLs
        cleaned = _sanitize_gemini_metadata({
            "title": "Khaab @RapRelease [Music-fa.com]",
            "artist": "Hoomaan",
            "album": "None",
            "year": None,
            "genre": "N/A",
            "track_number": "04 / 12",
            "cover_url": "not-a-url",
        })
        self.assertEqual(cleaned.get("title"), "Khaab")
        self.assertEqual(cleaned.get("artist"), "Hoomaan")
        self.assertNotIn("album", cleaned)
        self.assertNotIn("year", cleaned)
        self.assertNotIn("genre", cleaned)
        self.assertEqual(cleaned.get("track_number"), "04/12")
        self.assertNotIn("cover_url", cleaned)

        # Title case preserves parentheses and acronyms
        self.assertEqual(standardize_title_case("black sun (remastered)"), "Black Sun (Remastered)")
        self.assertEqual(standardize_title_case("TM bax - EDM & R&B"), "TM Bax - EDM & R&B")

        # gemini_final_aggregator rejects hallucinated cover_url not present in harvested sources
        with patch("backend.apis._invoke_gemini_json") as mock_invoke:
            mock_invoke.return_value = (
                {
                    "title": "Tazegia",
                    "artist": "Sami Beigi",
                    "album": "Tazegia - Single",
                    "year": "2018",
                    "genre": "Persian Pop",
                    "cover_url": "https://hallucinated.example.com/fake.jpg",
                },
                "models/gemini-flash-lite-latest",
                None,
            )
            agg_meta, agg_err = gemini_final_aggregator(
                {},
                ["gemini_referee"],
                file_context={"filename": "04 - Sami Beigi - Tazegia.mp3"},
            )
            self.assertIsNone(agg_err)
            self.assertEqual(agg_meta["artist"], "Sami Beigi")
            self.assertNotIn("cover_url", agg_meta)

        # /api/identify pre-extracts messy filenames via Gemini and never writes literal "None"
        gem_dir = os.path.join(TEST_DIR, "gemini_identify_test")
        os.makedirs(gem_dir, exist_ok=True)
        messy_wav = os.path.join(gem_dir, "@RapRelease - Khaab - Hoomaan (320).wav")
        create_mock_wav(messy_wav)

        client = TestClient(app)
        with patch("backend.main.gemini_extract_metadata") as mock_extract:
            mock_extract.return_value = (
                {
                    "title": "Khaab",
                    "artist": "Hoomaan",
                    "album": "Khaab - Single",
                    "album_artist": "Hoomaan",
                    "year": "2023",
                    "genre": "Persian Rap",
                },
                None,
            )
            resp = client.post("/api/identify", json={
                "file_path": messy_wav,
                "pipeline": ["gemini_referee"],
                "skip_acoustid": True,
                "use_gemini_final": False,
            })
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["metadata"]["title"], "Khaab")
            self.assertEqual(data["metadata"]["artist"], "Hoomaan")
            self.assertEqual(data["metadata"]["album"], "Khaab - Single")
            self.assertEqual(data["metadata"]["year"], "2023")
            self.assertIn("Gemini AI", data["metadata"]["sources_used"])
            self.assertNotEqual(data["metadata"].get("year"), "None")

    def test_12_full_frame_link_detection_and_purge(self):
        """Verify links/domains/handles are detected and purged from ALL metadata frames (W*, COMM, TXXX, TPUB, USLT) and filenames."""
        from mutagen.wave import WAVE
        from mutagen.id3 import TIT2, TPE1, COMM, WXXX, WOAR, TPUB, TCOP, TXXX, USLT, Encoding
        from backend.apis import strip_links_and_domains, contains_links_or_domains
        from backend.tagger import find_links_in_file_tags

        # Verify emails, handles, punctuation-adjacent domains are stripped, while normal song names survive
        self.assertEqual(strip_links_and_domains("Song info@music-fa.com @RapRelease"), "Song")
        self.assertEqual(strip_links_and_domains("دانلود از:Nex1Music.ir - Track"), "دانلود از - Track")
        self.assertEqual(strip_links_and_domains("Khastam.mp3"), "Khastam.mp3")
        self.assertTrue(contains_links_or_domains("Visit t.me/mychannel"))
        self.assertTrue(contains_links_or_domains("admin@site.ir"))
        self.assertFalse(contains_links_or_domains("Pink Floyd - Comfortably Numb"))

        # Create a WAV with links planted in every kind of ID3 frame
        link_dir = os.path.join(TEST_DIR, "link_purge_test")
        os.makedirs(link_dir, exist_ok=True)
        dirty_wav = os.path.join(link_dir, "My Song [Music-fa.com] @RapRelease.wav")
        create_mock_wav(dirty_wav)

        audio = WAVE(dirty_wav)
        audio.add_tags()
        audio.tags["TIT2"] = TIT2(encoding=Encoding.UTF8, text=["My Song (Nex1Music.ir)"])
        audio.tags["TPE1"] = TPE1(encoding=Encoding.UTF8, text=["Great Artist - www.site.com"])
        audio.tags["COMM"] = COMM(encoding=Encoding.UTF8, lang="eng", desc="", text=["Downloaded from https://music-fa.com"])
        audio.tags["WXXX"] = WXXX(encoding=Encoding.UTF8, desc="Website", url="https://nex1music.ir")
        audio.tags["WOAR"] = WOAR(url="https://radiojavan.com/artist")
        audio.tags["TPUB"] = TPUB(encoding=Encoding.UTF8, text=["UpMusics.com"])
        audio.tags["TCOP"] = TCOP(encoding=Encoding.UTF8, text=["Copyright info@spam.ir"])
        audio.tags["TXXX:Website"] = TXXX(encoding=Encoding.UTF8, desc="Website", text=["https://example.org"])
        audio.tags["USLT"] = USLT(encoding=Encoding.UTF8, lang="eng", desc="", text="@RapRelease\nReal lyric line\nhttps://t.me/spam")
        audio.save()

        # Verify scan detects links across frames and filename
        client = TestClient(app)
        scan_resp = client.get("/api/scan", params={"path": link_dir})
        self.assertEqual(scan_resp.status_code, 200)
        scanned = scan_resp.json()["files"][0]
        self.assertTrue(scanned["has_links"])
        for expected_frame in ("WXXX", "WOAR", "COMM", "TPUB", "USLT", "filename"):
            self.assertIn(expected_frame, scanned["link_fields"])

        # Run /api/clean-links
        clean_resp = client.post("/api/clean-links", json={"file_paths": [dirty_wav], "clean_filenames": True})
        self.assertEqual(clean_resp.status_code, 200)
        cdata = clean_resp.json()
        self.assertTrue(cdata["success"])
        self.assertEqual(cdata["cleaned"], 1)
        saved_path = cdata["results"][0]["saved_path"]
        self.assertTrue(os.path.exists(saved_path))
        self.assertEqual(os.path.basename(saved_path), "My Song.wav")

        # Verify ZERO links remain in any frame
        self.assertEqual(find_links_in_file_tags(saved_path), [])
        reloaded = WAVE(saved_path)
        self.assertFalse(any(k.startswith("W") for k in reloaded.tags.keys()))
        self.assertNotIn("TPUB", reloaded.tags)
        self.assertNotIn("TXXX:Website", reloaded.tags)
        self.assertEqual(str(reloaded.tags["TIT2"]), "My Song")
        self.assertEqual(str(reloaded.tags["TPE1"]), "Great Artist")
        uslt = [f for f in reloaded.tags.values() if isinstance(f, USLT)][0]
        self.assertEqual(uslt.text, "Real lyric line")

    def test_13_browse_folder_endpoint(self):
        """Verify /api/browse-folder returns selected directory or cancelled state."""
        from unittest.mock import patch
        client = TestClient(app)

        with patch("backend.main._open_native_folder_dialog", return_value=TEST_DIR):
            resp = client.post("/api/browse-folder", json={"initial_dir": TEST_DIR, "title": "Pick Folder"})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"])
            self.assertEqual(data["path"], TEST_DIR)
            self.assertFalse(data["cancelled"])

        with patch("backend.main._open_native_folder_dialog", return_value=None):
            resp = client.post("/api/browse-folder", json={})
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertTrue(data["success"])
            self.assertIsNone(data["path"])
            self.assertTrue(data["cancelled"])

if __name__ == "__main__":
    unittest.main()
