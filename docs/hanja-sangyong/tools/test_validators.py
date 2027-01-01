#!/usr/bin/env python3
"""Unit tests for tools/validate_content.py, check_bundles.py, char_card.py and check_readings.py (stdlib unittest, no network).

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
import char_card  # noqa: E402
import check_bundles  # noqa: E402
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

GOOD_EXT_BUNDLE = {
    "id": "med-14",
    "desk": "med",
    "name": "암과 금융",
    "theme": "병원과 은행 기사에 나오는 확장 글자",
    "headline": {"text": "肝癌 金融", "gloss": "간암 치료비와 금융 지원"},
    "story": "肝癌 치료비가 커지면 金融 지원이 뉴스에 나오니, 癌과 融을 묶어서 기억해 보자.",
    "chars": [
        {
            "char": "癌",
            "hun_eum": "암 암",
            "formation": "형성",
            "structure": "疒(뜻: 병)과 嵒(음: 암)이 합쳐져 몸에 생기는 병 '암'을 뜻한다.",
            "parts": [{"part": "疒", "role": "뜻", "note": "병"}, {"part": "嵒", "role": "음", "note": "암"}],
            "words": [
                {"word": "肝癌", "reading": "간암", "meaning": "간에 생긴 암", "news": "간암 환자가 늘고 있다"},
                {"word": "癌細胞", "reading": "암세포", "meaning": "암을 이루는 세포", "news": "암세포 성장을 막는 약이 나왔다"},
            ],
            "tip": "疒 병 중에서도 바위 같은 혹이 생기는 병.",
        },
        {
            "char": "融",
            "hun_eum": "녹을 융",
            "formation": "형성",
            "structure": "鬲(뜻: 솥)과 蟲(음: 충→융)이 합쳐져 솥에서 김이 올라 녹는다는 뜻이다.",
            "parts": [{"part": "鬲", "role": "뜻", "note": "솥"}, {"part": "蟲", "role": "음", "note": "충→융"}],
            "words": [
                {"word": "金融", "reading": "금융", "meaning": "돈을 융통함", "news": "금융 당국이 대출 규제를 발표했다"},
                {"word": "融資", "reading": "융자", "meaning": "자금을 빌려줌", "news": "정부가 저금리 융자를 확대한다"},
            ],
            "tip": "鬲 솥 위의 김처럼 돈이 녹아 흐르는 것이 金融.",
        },
    ],
}
EXT_BUNDLES = {"med-14": {"id": "med-14", "desk": "med", "name": "암과 금융", "theme": "t", "chars": "癌融", "tier": "ext"}}


def good():
    return copy.deepcopy(GOOD_BUNDLE)


def good_ext():
    return copy.deepcopy(GOOD_EXT_BUNDLE)


def validate(*files, bundles=BUNDLES, base=BASE):
    """files: (name, data) pairs -> list of Issues (finish() included)."""
    v = vc.Validator(vc.Context(base, bundles))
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

    def test_ext_level_bundle_is_accepted(self):
        self.assertEqual(BASE["癌"]["level"], "ext")
        self.assertEqual(errors(("med-w20.json", [good_ext()]), bundles=EXT_BUNDLES), [])

    def test_ext_hun_eum_still_needs_matching_eum(self):
        b = good_ext()
        b["chars"][0]["hun_eum"] = "암 염"
        self.assertFails(b, "eum", name="med-w20.json", bundles=EXT_BUNDLES)

    def test_ext_hun_eum_outside_hun_ref_only_warns(self):
        issues = validate(("med-w20.json", [good_ext()]), bundles=EXT_BUNDLES)
        self.assertEqual([i for i in issues if i.level == "WARN"], [])
        b = good_ext()
        b["chars"][1]["hun_eum"] = "섞을 융"
        issues = validate(("med-w20.json", [b]), bundles=EXT_BUNDLES)
        self.assertEqual([i for i in issues if i.level == "ERROR"], [])
        warns = [i for i in issues if i.level == "WARN" and i.path == "hun_eum"]
        self.assertEqual(len(warns), 1, issues)
        self.assertIn("녹을", warns[0].msg)

    def test_ext_part_must_be_hanja(self):
        b = good_ext()
        b["chars"][0]["parts"][0]["part"] = "병"
        self.assertFails(b, "part", name="med-w20.json", bundles=EXT_BUNDLES)

    def test_ext_simplified_form_is_rejected(self):
        b = good_ext()
        b["chars"][0]["tip"] = "乔 같은 약자는 쓰지 말자."
        self.assertFails(b, "乔", name="med-w20.json", bundles=EXT_BUNDLES)

    def test_banned_forms_never_hit_the_book_itself(self):
        self.assertEqual(vc.BANNED_FORMS & set(BASE), set())
        base = {**BASE, "体": {**BASE["選"]}}  # a banned form is fine once it is a real book char
        b = good()
        b["chars"][1]["tip"] = "体 같은 글자도 책의 글자라면 쓸 수 있다."
        self.assertEqual(errors(("pol-w01.json", [b]), base=base), [])

    def write_bundles(self, bundles):
        d = tempfile.TemporaryDirectory(dir=TOOLS)
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "bundles.json"
        p.write_text(json.dumps(bundles, ensure_ascii=False), encoding="utf8")
        return p

    def test_bundle_tier_must_match_char_levels(self):
        for bundle, wrong in (({**EXT_BUNDLES["med-14"], "chars": "癌選"}, "選"),
                              ({**BUNDLES["pol-01"], "chars": "選癌"}, "癌")):
            issues = vc.check_bundles_file(vc.Context(BASE, {bundle["id"]: bundle}), self.write_bundles([bundle]))
            self.assertTrue(any(i.level == "ERROR" and i.path == "tier" and i.char == wrong for i in issues), issues)

    def test_complete_requires_all_3000_chars(self):
        with tempfile.TemporaryDirectory(dir=TOOLS) as d:
            d = Path(d)
            (d / "bundles.json").write_text(json.dumps(list(BUNDLES.values()), ensure_ascii=False), encoding="utf8")
            (d / "content").mkdir()
            (d / "content" / "pol-w01.json").write_text(json.dumps([good()], ensure_ascii=False), encoding="utf8")
            small = {c: BASE[c] for c in "選擧政治"}
            (d / "small_base.json").write_text(json.dumps(small, ensure_ascii=False), encoding="utf8")
            common = ["--all", "--complete", "--batches", str(d / "none.json"), "--bundles", str(d / "bundles.json"),
                      "--content-dir", str(d / "content")]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(vc.main(common + ["--base", str(d / "small_base.json")]), 1)
                small_text = out.getvalue()
                out.truncate(0)
                out.seek(0)
                self.assertEqual(vc.main(common), 1)
            self.assertIn("has 4 chars; the complete book has 3,000", small_text)
            text = out.getvalue()
            self.assertIn("still missing (of 3,000 chars)", text)
            self.assertIn("core chars 2/1800", text)
            self.assertIn("ext chars 0/1200", text)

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


class CheckBundlesTiers(unittest.TestCase):
    """Two-section layout (core first, then ext) on a tiny synthetic book built from real chars_base records."""

    DESKS = check_bundles.DESKS

    @classmethod
    def setUpClass(cls):
        cls.core = [c for c, r in BASE.items() if r["level"] in ("mid", "high")][:60]
        cls.ext = [c for c, r in BASE.items() if r["level"] == "ext"][:12]
        cls.base = {c: BASE[c] for c in cls.core + cls.ext}

    def data(self):
        bundles, batches = [], []
        for i, d in enumerate(self.DESKS):
            bundles.append({"id": f"{d}-01", "desk": d, "name": "핵심 묶음", "theme": "시험용 묶음",
                            "chars": "".join(self.core[i * 6:i * 6 + 6])})  # tier omitted = core
            batches.append({"id": f"W{i + 1:02d}", "desk": d, "bundles": [f"{d}-01"], "chars": 6})
        for j, d in enumerate(("pol", "eco")):
            bundles.append({"id": f"{d}-02", "desk": d, "name": "확장 묶음", "theme": "시험용 확장 묶음",
                            "chars": "".join(self.ext[j * 6:j * 6 + 6]), "tier": "ext"})
            batches.append({"id": f"W{11 + j}", "desk": d, "bundles": [f"{d}-02"], "chars": 6, "tier": "ext"})
        return bundles, batches

    def run_checks(self, bundles, batches):
        errs, _, _, _ = check_bundles.run(self.base, bundles, batches, whole_book=False)
        return errs

    def assertFails(self, bundles, batches, needle):
        errs = self.run_checks(bundles, batches)
        self.assertTrue(any(needle in e for e in errs), f"expected {needle!r} in {errs}")

    def test_valid_core_then_ext_sections(self):
        self.assertEqual(self.run_checks(*self.data()), [])

    def test_whole_book_must_be_1800_plus_1200(self):
        self.assertEqual(check_bundles.run(BASE, None, None)[0], [])
        short = dict(BASE)
        del short[next(c for c, r in BASE.items() if r["level"] == "ext")]
        errs = check_bundles.run(short, None, None)[0]
        self.assertTrue(any("3,000" in e for e in errs), errs)

    def test_ext_char_in_core_bundle_is_rejected(self):
        bundles, batches = self.data()
        bundles[0]["chars"] = self.ext[0] + bundles[0]["chars"][1:]
        bundles[10]["chars"] = self.core[0] + bundles[10]["chars"][1:]
        self.assertFails(bundles, batches, "not allowed in a core bundle")
        self.assertFails(bundles, batches, "not allowed in a ext bundle")

    def test_core_bundle_after_ext_section_is_rejected(self):
        bundles, batches = self.data()
        bundles.append(bundles.pop(0))
        self.assertFails(bundles, batches, "after the ext section")

    def test_ids_continue_across_sections(self):
        bundles, batches = self.data()
        bundles[10]["id"] = "pol-01"
        batches[10]["bundles"] = ["pol-01"]
        self.assertFails(bundles, batches, "not sequential")

    def test_desks_grouped_again_inside_the_ext_section(self):
        bundles, batches = self.data()
        bundles[10], bundles[11] = bundles[11], bundles[10]
        self.assertFails(bundles, batches, "appears after a later desk")

    def test_unknown_tier_is_rejected(self):
        bundles, batches = self.data()
        bundles[10]["tier"] = "extra"
        self.assertFails(bundles, batches, "tier must be")

    def test_batch_must_not_mix_tiers(self):
        bundles, batches = self.data()
        batches[0] = {"id": "W01", "desk": "pol", "bundles": ["pol-01", "pol-02"], "chars": 12}
        del batches[10]
        batches[10]["id"] = "W11"
        self.assertFails(bundles, batches, "mixes tiers")

    def test_batch_tier_must_match_its_bundles(self):
        bundles, batches = self.data()
        del batches[10]["tier"]
        self.assertFails(bundles, batches, "tier 'core' but its bundles are 'ext'")

    def test_batch_ids_must_be_consecutive(self):
        bundles, batches = self.data()
        batches[11]["id"] = "W13"
        self.assertFails(bundles, batches, "expected id W12")

    def test_ext_batches_must_follow_all_core_batches(self):
        bundles, batches = self.data()
        batches[9], batches[10] = batches[10], batches[9]
        batches[9]["id"], batches[10]["id"] = "W10", "W11"
        self.assertFails(bundles, batches, "batches are not in order")


class CharCard(unittest.TestCase):
    def test_ext_card_shows_grade_hun_ref_and_ext_label(self):
        card = char_card.card("串")
        self.assertIn("확장 2급", card)
        self.assertIn("hun_ref", card)
        self.assertIn("꿸 / 땅이름", card)

    def test_core_card_has_no_grade_or_hun_ref(self):
        card = char_card.card("選")
        self.assertIn("중학", card)
        self.assertNotIn("hun_ref", card)

    def test_bundle_and_batch_options_work_for_ext(self):
        with tempfile.TemporaryDirectory(dir=TOOLS) as d:
            d = Path(d)
            bundle = {"id": "med-14", "desk": "med", "name": "암과 금융", "theme": "확장 글자", "chars": "癌融", "tier": "ext"}
            (d / "bundles.json").write_text(json.dumps([bundle], ensure_ascii=False), encoding="utf8")
            (d / "batches.json").write_text(json.dumps(
                [{"id": "W20", "desk": "med", "bundles": ["med-14"], "chars": 2, "tier": "ext"}]), encoding="utf8")
            for args in (["--bundle", "med-14"], ["--batch", "W20"]):
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(char_card.main(args, data_dir=d), 0)
                text = out.getvalue()
                self.assertIn("=== med-14 [med/ext]", text)
                self.assertIn("확장 2급", text)
                self.assertIn("녹을", text)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(char_card.main(["--batch", "W99"], data_dir=d), 1)
            self.assertIn("no such batch", err.getvalue())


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
