#!/usr/bin/env python3
"""Offline checks for the pure functions behind narrate.py / stt_check.py (no Azure, no ffmpeg).

Run: ~/.venvs/mai-tts/bin/python -m unittest tools/test_lecture_tools.py   (from docs/vite/lecture)
"""
import array
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lecture_common as lc  # noqa: E402
import stt_check  # noqa: E402


def tone(seconds, amp=8000):
    n = int(lc.SAMPLE_RATE * seconds)
    return array.array("h", [amp if i % 2 else -amp for i in range(n)]).tobytes()


class SplitTests(unittest.TestCase):
    def test_markup_is_never_split_and_resolves(self):
        raw = "{Vite|비트}는 빠릅니다. {Node.js 20|노드 이십}을 씁니까? 네."
        self.assertEqual(len(lc.split_sentences(raw)), 3)
        s = lc.build_slide(1, raw)
        self.assertEqual(s.sentences[0].display, "Vite는 빠릅니다.")
        self.assertEqual(s.sentences[0].speak, "비트는 빠릅니다.")
        self.assertEqual(s.sentences[1].display, "Node.js 20을 씁니까?")

    def test_period_inside_a_display_part_does_not_cut(self):
        self.assertEqual(len(lc.split_sentences("{a. b|에이 비}가 좋습니다. 네.")), 2)

    def test_hash_depends_on_voice_and_speak_text_only(self):
        a = lc.build_slide(1, "{Vite|비트}는 빠릅니다.")
        b = lc.build_slide(2, "{VITE|비트}는 빠릅니다.")
        c = lc.build_slide(1, "{Vite|비트}는 빠릅니다.", voice="other")
        self.assertEqual(a.sentences[0].hash, b.sentences[0].hash)
        self.assertNotEqual(a.sentences[0].hash, c.sentences[0].hash)


class OnlyTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(lc.parse_only("5,12-14", 89), {5, 12, 13, 14})
        self.assertIsNone(lc.parse_only(None, 89))

    def test_rejects(self):
        for bad in ("0", "90", "9-3", "x"):
            with self.assertRaises(lc.ToolError):
                lc.parse_only(bad, 89)

    def test_ranges(self):
        self.assertEqual(lc.ranges([1, 2, 3, 7, 9, 10]), "1-3,7,9-10")


class CerTests(unittest.TestCase):
    def test_ignores_spaces_punctuation(self):
        self.assertEqual(stt_check.cer("비트는 빠릅니다.", "비트는빠릅니다"), 0.0)

    def test_counts_substitutions(self):
        self.assertAlmostEqual(stt_check.cer("가나다라", "가나다마"), 0.25)

    def test_empty_reference(self):
        self.assertEqual(stt_check.cer("", ""), 0.0)
        self.assertEqual(stt_check.cer("", "가"), 1.0)


class AssembleTests(unittest.TestCase):
    def setUp(self):
        self.saved = dict(lc.ASSEMBLY)

    def tearDown(self):
        lc.ASSEMBLY.clear()
        lc.ASSEMBLY.update(self.saved)

    def test_trim_removes_dead_air_but_keeps_speech(self):
        raw = bytes(lc.SAMPLE_RATE * 2 // 2) + tone(0.5) + bytes(lc.SAMPLE_RATE * 2 * 8 // 10)  # 0.5 s lead, 0.8 s tail
        out = lc.trim_pcm(raw)
        self.assertAlmostEqual(lc.pcm_seconds(out), 0.03 + 0.5 + 0.12, delta=0.021)
        self.assertGreaterEqual(max(array.array("h", out)), 8000)

    def test_trim_leaves_digital_silence_alone(self):
        silent = bytes(lc.SAMPLE_RATE * 2)
        self.assertEqual(lc.trim_pcm(silent), silent)

    def test_offsets_are_head_clip_gap_clip_tail(self):
        lc.ASSEMBLY["trim"] = None
        a, b = tone(1.0), tone(0.5)
        pcm, spans, total = lc.assemble([a, b])
        self.assertAlmostEqual(spans[0][0], lc.HEAD_MS / 1000)
        self.assertAlmostEqual(spans[0][1] - spans[0][0], 1.0)
        self.assertAlmostEqual(spans[1][0] - spans[0][1], lc.GAP_MS / 1000)
        self.assertAlmostEqual(total, spans[1][1] + lc.TAIL_MS / 1000)
        self.assertAlmostEqual(lc.pcm_seconds(pcm), total)


if __name__ == "__main__":
    unittest.main()
