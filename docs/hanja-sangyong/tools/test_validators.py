#!/usr/bin/env python3
"""Unit tests for tools/validate_content.py and tools/check_readings.py (stdlib unittest, no network).

run:  python3 tools/test_validators.py        (or: python3 -m unittest discover -s tools -p 'test_*.py')
"""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import check_readings  # noqa: E402
import validate_content as vc  # noqa: E402

ROOT = TOOLS.parent
BASE = json.loads((ROOT / "data" / "chars_base.json").read_text(encoding="utf8"))

GOOD_BUNDLE = {
    "id": "pol-01",
    "desk": "pol",
    "name": "선거와 투표",
    "theme": "선거 기사에 나오는 글자",
    "headline": {"text": "選擧 當選 擧行", "gloss": "선거에서 당선되고 행사를 거행함"},
    "story": "選擧에서 뽑힌 사람은 當選을 알리고, 손을 들어 擧行하는 모습으로 이어서 외워 보자.",
    "chars": [
        {
            "char": "選",
            "hun_eum": "가릴 선",
            "formation": "형성",
            "structure": "辶(뜻: 가다)과 巽(음: 손)이 합쳐져 사람을 골라 보낸다는 뜻이 되었다고 본다.",
            "parts": [{"part": "辶", "role": "뜻", "note": "가다"}, {"part": "巽", "role": "음", "note": "손→선"}],
            "words": [
                {"word": "選手", "reading": "선수", "meaning": "경기에 뽑힌 사람", "news": "대표 선수가 금메달을 땄다"},
                {"word": "當選", "reading": "당선", "meaning": "선거에서 뽑힘", "news": "신임 시장이 당선됐다"},
            ],
            "tip": "辶 길을 가며 사람을 가려 뽑는다고 외우자.",
            "confusable": {"char": "遷", "diff": "遷은 '옮길 천', 選은 '가릴 선'이다."},
        },
        {
            "char": "擧",
            "hun_eum": "들 거",
            "formation": "형성",
            "structure": "手(뜻: 손)와 與(음: 여)가 합쳐져 두 손으로 들어 올린다는 뜻이 되었다.",
            "parts": [{"part": "手", "role": "뜻", "note": "손"}, {"part": "與", "role": "음", "note": "여→거"}],
            "words": [
                {"word": "擧行", "reading": "거행", "meaning": "의식을 치름", "news": "기념식이 거행됐다"},
                {"word": "擧手", "reading": "거수", "meaning": "손을 듦", "news": "거수 표결로 안건을 정했다"},
            ],
            "tip": "手 손으로 與 함께 들어 올린다고 외우자.",
        },
    ],
}
BUNDLES = {"pol-01": {"id": "pol-01", "desk": "pol", "name": "선거와 투표", "theme": "t", "chars": "選擧"},
           "pol-02": {"id": "pol-02", "desk": "pol", "name": "정치", "theme": "t", "chars": "政治"}}


def good():
    return copy.deepcopy(GOOD_BUNDLE)


def validate(*files, bundles=BUNDLES):
    """files: (name, data) pairs -> list of Issues (finish() included)."""
    v = vc.Validator(vc.Context(BASE, bundles))
    for name, data in files:
        v.check_file(name, data)
    v.finish()
    return v.issues


def errors(*files, **kw):
    return [i for i in validate(*files, **kw) if i.level == "ERROR"]


class ValidateContent(unittest.TestCase):
    def assertFails(self, data, needle, name="pol-w01.json", **kw):
        errs = errors((name, [data] if isinstance(data, dict) else data), **kw)
        msgs = [f"{e.path}: {e.msg}" for e in errs]
        self.assertTrue(any(needle in m for m in msgs), f"expected {needle!r} in {msgs}")
        return errs

    def test_good_bundle_has_no_errors(self):
        self.assertEqual(errors(("pol-w01.json", [good()])), [])

    def test_wrong_eum_in_hun_eum(self):
        b = good()
        b["chars"][0]["hun_eum"] = "가릴 신"
        self.assertFails(b, "eum")

    def test_hun_eum_needs_single_space(self):
        b = good()
        b["chars"][0]["hun_eum"] = "가릴  선"
        self.assertFails(b, "hun_eum")

    def test_hyeongseong_needs_eum_part(self):
        b = good()
        b["chars"][0]["parts"][1]["role"] = "뜻"
        self.assertFails(b, "음")

    def test_sanghyeong_must_not_have_eum_part(self):
        b = good()
        b["chars"][0]["formation"] = "상형"
        self.assertFails(b, "음")

    def test_hoeui_needs_two_meaning_parts(self):
        b = good()
        b["chars"][0]["formation"] = "회의"
        self.assertFails(b, "뜻")

    def test_length_limit(self):
        b = good()
        b["story"] = "選" * 111
        self.assertFails(b, "110")

    def test_latin_is_rejected_but_allowlist_passes(self):
        b = good()
        b["chars"][1]["tip"] = "手 hello 외우자."
        self.assertFails(b, "latin")
        b = good()
        b["chars"][1]["tip"] = "手 KTX 뉴스에서 자주 나온다."
        self.assertEqual(errors(("pol-w01.json", [b])), [])

    def test_simplified_form_is_rejected(self):
        b = good()
        b["chars"][1]["tip"] = "体 같은 약자는 쓰지 말자."
        self.assertFails(b, "体")

    def test_chars_must_match_bundles_json_order(self):
        b = good()
        b["chars"].reverse()
        self.assertFails(b, "bundles.json")

    def test_unknown_bundle_id(self):
        b = good()
        b["id"] = "pol-99"
        self.assertFails(b, "bundle")

    def test_reading_syllable_count(self):
        b = good()
        b["chars"][0]["words"][0]["reading"] = "선수님"
        self.assertFails(b, "syllable")

    def test_word_must_contain_its_char(self):
        b = good()
        b["chars"][0]["words"][0].update(word="擧手", reading="거수")
        self.assertFails(b, "contain")

    def test_word_count_two_or_three(self):
        b = good()
        b["chars"][0]["words"] = b["chars"][0]["words"][:1]
        self.assertFails(b, "words")

    def test_missing_field(self):
        b = good()
        del b["chars"][0]["tip"]
        self.assertFails(b, "missing required field")

    def test_duplicate_char_across_files(self):
        other = good()
        other["id"] = "pol-02"
        errs = errors(("pol-w01.json", [good()]), ("pol-w02.json", [other]),
                      bundles={**BUNDLES, "pol-02": {**BUNDLES["pol-02"], "chars": "選擧"}})
        self.assertTrue(any("duplicate" in e.msg for e in errs), [e.msg for e in errs])

    def test_cli_exit_codes_and_all_coverage(self):
        with tempfile.TemporaryDirectory(dir=TOOLS) as d:
            d = Path(d)
            (d / "bundles.json").write_text(json.dumps(list(BUNDLES.values()), ensure_ascii=False), encoding="utf8")
            (d / "content").mkdir()
            ok = d / "content" / "pol-w01.json"
            ok.write_text(json.dumps([good()], ensure_ascii=False), encoding="utf8")
            bad = good()
            bad["chars"][0]["hun_eum"] = "가릴 신"
            bad_path = d / "pol-bad.json"
            bad_path.write_text(json.dumps([bad], ensure_ascii=False), encoding="utf8")
            common = ["--bundles", str(d / "bundles.json"), "--batches", str(d / "none.json")]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(vc.main([str(ok)] + common), 0)
                self.assertEqual(vc.main([str(bad_path)] + common), 1)
                self.assertEqual(vc.main(["--all", "--content-dir", str(d / "content")] + common), 1)  # bundles.json
            text = out.getvalue()
            self.assertIn("pol-01/選", text)  # messages are bundle/char addressable
            self.assertIn("coverage", text)


class CheckReadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chk = check_readings.ReadingChecker()

    def test_correct_readings_pass(self):
        for word, reading in [("不當", "부당"), ("不可", "불가"), ("女子", "여자"), ("子女", "자녀"), ("六月", "유월"),
                              ("十月", "시월"), ("分列", "분열"), ("比率", "비율"), ("羅列", "나열"), ("勞動", "노동"),
                              ("法律", "법률"), ("熱烈", "열렬"), ("選擧", "선거"), ("修學旅行", "수학여행")]:
            self.assertEqual(self.chk.check(word, reading), [], f"{word} {reading}")

    def test_suspicious_readings_warn(self):
        for word, reading, needle in [("不當", "불당", "부"), ("女子", "녀자", "두음법칙"), ("十月", "십월", "시월"),
                                      ("選擧", "선꺼", "경음화"), ("分列", "분렬", "열"), ("發展", "발잔", "not a known"),
                                      ("選擧", "선", "syllable")]:
            msgs = self.chk.check(word, reading)
            self.assertTrue(any(needle in m for m in msgs), f"{word} {reading}: {msgs}")

    def test_cli_never_fails(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(check_readings.main(["--word", "不當=불당"]), 0)
        self.assertIn("WARN", out.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
