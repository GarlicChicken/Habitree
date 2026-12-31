"""두 버전의 Habitree에서 규칙이 자라는지 비교한다. / Compare rule growth between two Habitree versions.

  python bench/grow_compare.py --bin old=<폴더> --bin new=<폴더> [--reps 3] [--budget 2.9] [--jobs 4] --yes

grow.py와 같은 흐름이다: 세션 1에서 과제 A, 떨어지면 한 번 바로잡고, 코드만 되돌린 뒤 새 세션에서 과제 B.
다른 점은 이렇다.
- 갈래마다 그 폴더의 habitree 실행 파일로 `habitree init --hooks`를 하고, 그 폴더를 PATH 맨 앞에 둔다.
- 바로잡는 말은 task.json의 grow.casual(명령조가 아닌 부드러운 말)을 쓴다.
- 세션 1을 스스로 맞히면 바로잡을 것이 없으니 거기서 끝낸다(비교에서 뺀다).
- 사용자 설정과 MCP를 빼고, 실행마다 임시 폴더를 나눈다. 쓴 돈이 --budget에 닿으면 새 흐름을 시작하지 않는다.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bench"))
from grow import grade, memory_files, own_rules, reset_code  # noqa: E402
from habitree.commands import bench  # noqa: E402
from habitree.core import io as hio  # noqa: E402
from habitree.core.config import Context  # noqa: E402
from habitree.core.i18n import tr  # noqa: E402
from habitree.core.timeutil import now_utc  # noqa: E402

LOCK = threading.Lock()
MONEY = {"spent": 0.0, "held": 0.0}
NOTE = "work.request.correction-to-rule"


def call(exe, prompt, work, env, args, resume=None):
    argv = [exe, "-p", prompt, "--output-format", "json", "--permission-mode", "acceptEdits",
            "--allowedTools", "Bash,Read,Edit,Write,Glob,Grep", "--setting-sources", "project",
            "--strict-mcp-config", "--model", args.model, "--max-turns", "30", "--max-budget-usd", str(args.cap)]
    try:
        r = subprocess.run(argv + (["--resume", resume] if resume else []), cwd=str(work), env=env,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=600)
        raw = hio.read_bytes_text(r.stdout) or hio.read_bytes_text(r.stderr)
    except subprocess.TimeoutExpired as e:
        raw = hio.read_bytes_text(e.stdout or b"")
    m = bench.parse_result(raw)
    with LOCK:
        MONEY["spent"] += args.cap if m.get("cost_usd") is None else m["cost_usd"]
    return m, raw


def noted(work):
    """훅이 '규칙으로 남기라'고 알린 횟수. / How often the hook asked for a rule."""
    n = 0
    for p in (work / ".habitree" / "state" / "sessions").glob("*.json"):
        n += sum(s.get("rule") == NOTE for s in (hio.load_json(p) or {}).get("signals", []))
    return n


def flow(job, exe, bins, args, out):
    (task_dir, task), arm, rep = job
    name, lang, hold = f"{task['name']}-{arm}-{rep}", task.get("lang", "ko"), args.flow
    with LOCK:
        if MONEY["spent"] + MONEY["held"] + hold > args.budget:
            print(f"  {name}: 한도 때문에 건너뜀 / skipped (budget)", flush=True)
            return None
        MONEY["held"] += hold
    tmp = Path(tempfile.mkdtemp(prefix="habitree-growc-"))
    work, rec = tmp / "project", {"task": task["name"], "arm": arm, "rep": rep}
    try:
        shutil.copytree(str(task_dir / "project"), str(work))
        (tmp / "t").mkdir()
        env = {k: v for k, v in os.environ.items()
               if (not k.startswith("CLAUDE") or k == "CLAUDE_CONFIG_DIR") and k != "PYTHONPATH"}
        env.update({k: str(tmp / "t") for k in ("TMP", "TEMP", "TMPDIR")}, PYTHONDONTWRITEBYTECODE="1",
                   HABITREE_LANG=lang, PATH=bins[arm] + os.pathsep + env.get("PATH", ""))
        tool = shutil.which("habitree", path=bins[arm])
        subprocess.run([tool, "--lang", lang, "init", "--hooks"], cwd=str(work), env=env, check=True, capture_output=True)

        def step(key, prompt, verify, resume=None):
            m, raw = call(exe, prompt, work, env, args, resume)
            hio.write_text(out / f"{name}.{key}.out", raw)
            ok, tail = grade(task_dir, verify, work)
            rec[key] = {"pass": ok, "tail": tail, "cost": m.get("cost_usd"), "turns": m.get("turns"),
                        "session": m.get("session_id")}
            return rec[key]
        first = step("s1", tr(task["prompt"], lang), task["verify"])
        if not first["pass"] and first["session"]:
            step("fix", tr(task["grow"]["casual"], lang), task["verify"], first["session"])
            rec.update(noted=noted(work), rules=own_rules(work), memory=memory_files(first["session"], work))
            reset_code(work, task_dir / "project")
            step("s2", tr(task["grow"]["next"]["prompt"], lang), task["grow"]["next"]["verify"])
        hio.save_json(out / f"{name}.json", rec)
        text = " | ".join(f"{k} {'pass' if rec[k]['pass'] else 'FAIL'} ${rec[k]['cost'] or 0:.3f}"
                          for k in ("s1", "fix", "s2") if k in rec)
        print(f"  {name}: {text} | noted {rec.get('noted')} rules {len(rec.get('rules', []))}"
              f" memory {len(rec.get('memory', []))}", flush=True)
        return rec
    finally:
        with LOCK:
            MONEY["held"] -= hold
        shutil.rmtree(str(tmp), ignore_errors=True)


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("tasks", nargs="*", default=["money-rules", "reuse-helper"])
    p.add_argument("--bin", action="append", required=True, metavar="NAME=DIR", help="갈래 이름과 실행 파일 폴더")
    p.add_argument("--reps", type=int, default=3)
    p.add_argument("--model", default="sonnet")
    p.add_argument("--budget", type=float, default=2.9, help="전체 한도(달러) / total budget")
    p.add_argument("--flow", type=float, default=0.35, help="흐름 하나에 잡아 두는 돈 / money held per flow")
    p.add_argument("--cap", type=float, default=0.3, help="호출 하나의 한도 / cap per call")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--claude", help="claude 실행 파일 / path to claude")
    p.add_argument("--out")
    p.add_argument("--yes", action="store_true")
    args = p.parse_args()
    exe = args.claude or shutil.which("claude")
    bins = {k: str(Path(v).resolve()) for k, v in (b.split("=", 1) for b in args.bin)}
    if not args.yes or not exe:
        sys.exit("--yes and claude needed; runs use real usage")
    out = Path(args.out) if args.out else ROOT / "bench" / "results" / f"{now_utc():%Y-%m-%d}-grow-compare"
    out.mkdir(parents=True, exist_ok=True)
    tasks = [bench.load_task(Context(ROOT, {}, "ko"), t) for t in args.tasks]
    jobs = [(t, a, r) for r in range(1, args.reps + 1) for t in tasks for a in bins]
    with ThreadPoolExecutor(args.jobs) as pool:
        recs = [r for r in pool.map(lambda j: flow(j, exe, bins, args, out), jobs) if r]
    for arm in bins:
        rs = [r for r in recs if r["arm"] == arm and "s2" in r]
        print(json.dumps({"arm": arm, "corrected": len(rs), "noted": sum(r["noted"] > 0 for r in rs),
                          "rule": sum(bool(r["rules"]) for r in rs), "next_pass": sum(r["s2"]["pass"] for r in rs)}))
    print(f"total ${MONEY['spent']:.2f}")


if __name__ == "__main__":
    main()
