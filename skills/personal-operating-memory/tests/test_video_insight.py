"""Offline behavioral checks: python3 -m unittest discover -s scripts -p 'test_*.py'."""
import tempfile
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import video_insight as vi


class InputAndEvidenceTests(unittest.TestCase):
    def test_real_share_text_routes_to_douyin(self):
        value = "7.10 复制打开抖音，看看【示例作者的作品】 https://v.douyin.com/yEyNctOKGoU/ ChB:/ 03/14"
        self.assertEqual(vi.extract_source(value), ("https://v.douyin.com/yEyNctOKGoU/", "douyin"))

    def test_youtube_short_and_full_links(self):
        for url in ("https://youtu.be/jNQXAC9IVRw", "https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://m.youtube.com/shorts/abc"):
            self.assertEqual(vi.extract_source(url)[1], "youtube")

    def test_lookalike_domains_are_rejected(self):
        for url in ("https://douyin.com.evil.example/a", "https://evilyoutube.com/a", "https://youtube.com@evil.example/a"):
            with self.assertRaises(ValueError):
                vi.extract_source(url)

    def test_mixed_recommendation_feed_selects_requested_video(self):
        payload = {"aweme_list": [
            {"aweme_id": "wrong", "desc": "recommendation", "video": {}},
            {"aweme_id": "123", "desc": "requested", "video": {"play_addr": {"url_list": ["https://cdn.example/video"]}}}
        ]}
        self.assertEqual(vi.matching_aweme(payload, "123")["desc"], "requested")
        with self.assertRaises(RuntimeError):
            vi.matching_aweme(payload, "456")

    def test_media_selection_does_not_use_background_music(self):
        item = {"music": {"play_url": {"url_list": ["https://cdn.example/song"]}},
                "video": {"play_addr_h264": {"url_list": ["https://cdn.example/video"]}}}
        self.assertEqual(vi.media_urls(item), ["https://cdn.example/video"])

    def test_no_audio_is_recorded_without_fabricated_transcript(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(vi, "probe", return_value={"streams": [{"codec_type": "video"}]}):
            result = vi.transcribe(Path(temp)/"silent.mp4", Path(temp), None, "auto")
            self.assertEqual(result["status"], "no_audio")
            self.assertFalse((Path(temp)/"transcript.md").exists())

    def test_output_folder_cannot_silently_mix_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            vi.write_json(out/"source.json", {"input": "https://www.youtube.com/watch?v=another", "media_file": "media.mp4"})
            with self.assertRaisesRegex(RuntimeError, "another source"):
                vi.acquire("https://www.youtube.com/watch?v=jNQXAC9IVRw", out)

    def test_failed_retry_does_not_leave_review_marked_complete(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            vi.write_json(out / "status.json", {"summary": {"status": "completed"}, "asr": {"status": "ok"}, "ocr": {"status": "ok"}})
            vi.update_stage(out, "asr", {"status": "failed", "error": "model unavailable"})
            status = json.loads((out / "status.json").read_text())
            self.assertEqual(status["summary"]["status"], "pending_codex_review")
            self.assertEqual(status["asr"]["status"], "failed")
            self.assertEqual(status["ocr"]["status"], "ok")


if __name__ == "__main__":
    unittest.main()
