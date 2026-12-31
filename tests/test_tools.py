"""tools와 실패한 verify의 발췌. / Tests for tools and verify excerpts."""
import json
import sys
import unittest

from helpers import TempProject
from habitree.commands import tools, verify
from habitree.sessions import repeats


class TestTools(TempProject):
    def add(self, name, *cmd):
        code, out, err = self.cli("tools", "add", name, "--about", "시험", "--", *cmd)
        self.assertEqual(code, 0, out + err)

    def test_add_run_record_remove(self):
        self.write("t.py", "import sys\nsys.exit(3 if '--bad' in sys.argv else 0)\n")
        self.add("t", sys.executable, "t.py")
        self.assertNotEqual(self.cli("tools", "add", "t", "--", "x")[0], 0)  # 말없이 덮어쓰지 않는다
        self.assertEqual(self.cli("tools", "run", "t", "--key=SECRET")[0], 0)
        self.assertEqual(self.cli("tools", "run", "t", "--", "--bad")[0], 3)
        log = self.read(".habitree/state/tools.jsonl")
        self.assertNotIn("SECRET", log)
        self.assertEqual([json.loads(x)["exit"] for x in log.splitlines()], [0, 3])
        self.assertIn("2번", self.cli("tools", "list")[1])
        self.assertEqual(self.cli("tools", "remove", "t")[0], 0)
        self.assertTrue((self.root / "t.py").exists())

    def test_rules_asks_without_sessions(self):
        code, out, err = self.cli("rules", "asks", "--claude-dir", str(self.tmp / "none"))
        self.assertEqual(code, 0, err)
        self.assertIn("세션 기록이 없습니다", out)

    def test_review_suggests(self):
        old, new = "2026-01-01T00:00:00Z", tools.now_iso()
        reg = {n: {"cmd": ["x"], "added": "2026-01-01"} for n in ("bad", "same", "idle", "ok")}
        used = {"bad": [{"at": new, "exit": 1, "flags": []}] * 5, "idle": [{"at": old, "exit": 0, "flags": []}],
                "same": [{"at": new, "exit": 0, "flags": ["--fast"]}] * 5, "ok": [{"at": new, "exit": 0, "flags": []}]}
        self.assertEqual([r[:2] for r in tools.review(reg, used)], [("fix", "bad"), ("bake", "same"), ("remove", "idle")])


class TestRepeats(unittest.TestCase):
    def test_labels_hide_arguments(self):
        self.assertEqual(repeats.labels("cd x && FOO=1 npm test --token abc | tail -5"), {"npm test"})
        self.assertEqual(repeats.labels('python "D:/some where/x.py"; python -c "print(1)"'), set())
        self.assertEqual(repeats.labels("python -X utf8 tools/build.py --a"), {"python build.py"})
        self.assertEqual(repeats.labels("python - <<'E'\nimport os\nmake all\nE\ngit commit -m 'a b'"), {"git commit"})

    def test_counts_commands_and_inline_scripts(self):
        from habitree.sessions.model import Session, ToolCall
        ses = Session("s", "claude")
        for i, cmd in enumerate(["npm test", "npm test -- -x", "python -c 'print(1)'"]):
            ses.calls[i] = ToolCall(i, "Bash", {"command": cmd}, "main", i, None, None)
        data = repeats.collect([ses])
        self.assertEqual(data["inline_scripts"], {"count": 1, "sessions": 1})
        self.assertEqual(data["commands"], {"npm test": {"count": 2, "failed": 0, "sessions": 1}})


    def test_asks_finds_phrases_repeated_across_sessions(self):
        from habitree.sessions.model import Session
        rows = []
        for i, texts in enumerate((["이건 짧게 대답만 해 줘", "버튼을 조금 더 크게"], ["어때? 짧게 대답만"],
                                   ["짧게 대답만", "아직이야?", "<ide_opened_file>짧게 대답만 C:\\Users\\me\\a b.txt</ide_opened_file> 2026 10 28"], ["아직이야", "표로 정리해 줘"], ["아직이야?"])):
            ses = Session(f"s{i}", "claude")
            ses.human = [(None, t, n) for n, t in enumerate(texts)]
            rows.append(ses)
        self.assertEqual([(x["phrase"], x["sessions"], x["count"]) for x in repeats.asks(rows)],
                         [("짧게 대답만", 3, 3), ("아직이야", 3, 3)])
        self.assertEqual(repeats.asks(rows, min_sessions=4), [])


class TestVerifyExcerpt(TempProject):
    def test_failure_shows_cause_and_keeps_full_log(self):
        self.write("t.py", "print('0 errors so far')\nfor i in range(200): print('noise', i)\n"
                           "print('AssertionError: 원인')\nfor i in range(200): print('more', i)\nraise SystemExit(1)\n")
        self.write(".habitree/config.json", json.dumps({"lang": "ko", "verify": {"t": [sys.executable, "-X", "utf8", "t.py"]}}))
        code, out, _ = self.cli("verify")
        self.assertEqual(code, 1)
        self.assertIn("AssertionError: 원인", out)
        self.assertIn("more 199", out)
        self.assertLess(len(out.splitlines()), 60)
        self.assertIn("noise 100", self.read(".habitree/state/logs/verify-t.log"))

    def test_bench_grading_leaves_no_log(self):
        from types import SimpleNamespace
        r = verify.run_one(SimpleNamespace(root=self.root), "v", [sys.executable, "-c", "print('x\\n' * 99); exit(1)"], 60)
        self.assertEqual((r["status"], "log" in r), ("fail", False))

    def test_short_output_is_shown_whole(self):
        self.assertEqual(verify.excerpt(["a", "b"]), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
