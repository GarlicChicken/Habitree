"""tools: 되풀이하는 일을 찾아 도구로 등록하고, 쓴 기록을 보고 다듬는다. / Grow and trim project tools.

  habitree tools find                          세션 기록에서 되풀이한 명령 찾기
  habitree tools add build --about "…" -- python build.py --fast
  habitree tools run build [더할 인자]          셸 없이 실행하고 결과(종료 코드·시간)만 기록
  habitree tools list | review | remove build  목록 | 고칠 것과 뺄 것 | 등록 해제(스크립트 파일은 그대로)

제안만 하고 스스로 고치거나 지우지 않는다. 등록은 .habitree/tools.json(함께 쓰는 파일),
쓴 기록은 .habitree/state/tools.jsonl(이 컴퓨터에만, 인자 값은 남기지 않음). 자세히: docs/spec/tools.md
"""
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone

from .. import sessions
from ..core import HabitreeError
from ..core import io as hio
from ..core.state import ignore_state
from ..core.timeutil import local_date, now_iso, seconds_since
from ..sessions import repeats
from .verify import _exe

SUMMARY = {"ko": "되풀이하는 일 찾기, 프로젝트 도구 등록·실행, 쓴 기록으로 다듬기",
           "en": "Find repeated work, register and run project tools, improve them from usage"}
TOOLS_REL = ".habitree/tools.json"
MIN_COUNT, MIN_SESSIONS = 5, 2      # 이만큼 되풀이돼야 후보(한 세션에 몰린 것은 우연일 수 있다)
FAIL_RUNS, FAIL_RATIO = 5, 0.3      # 최근 실행이 이만큼 실패하면 고치기 제안
SAME_RUNS, SAME_RATIO = 5, 0.8      # 늘 붙는 옵션이면 등록한 명령에 넣기 제안
UNUSED_DAYS = 60
KEEP_LINES, MAX_BYTES = 1000, 300_000


def add_arguments(p):
    p.add_argument("action", choices=["find", "list", "add", "run", "review", "remove"])
    p.add_argument("name", nargs="?", help="도구 이름 / tool name")
    p.add_argument("--about", default="", help="하는 일 한 줄 / one line on what it does")
    p.add_argument("--force", action="store_true", help="add: 같은 이름을 덮어씀 / replace an existing tool")
    p.add_argument("--last", type=int, default=20, help="find: 최근 세션 수(기본 20) / recent sessions")
    p.add_argument("--moved", action="store_true",
                   help="find: 옮기기 전 경로에서 돈 기록도 포함 / include sessions run before the project moved here")
    p.add_argument("--claude-dir", help="Claude Code 설정 폴더 / config dir")
    p.add_argument("--json", action="store_true", help="find·list·review를 JSON으로 / JSON output")


def load(ctx):
    data = hio.load_json(ctx.p(TOOLS_REL), None) or {"version": 1, "tools": {}}
    if not isinstance(data.get("tools"), dict):
        raise HabitreeError(f"{TOOLS_REL}: tools")
    return data


def log_path(ctx):
    return ctx.state_dir / "tools.jsonl"


def record(ctx, name, args, code, seconds):
    """옵션 이름만 남긴다(값에는 비밀이 있을 수 있다). / Keep option names only, never values."""
    flags = sorted({a.split("=", 1)[0] for a in args if re.match(r"^--?[A-Za-z][\w-]*(=|$)", a)})
    row = {"at": now_iso(), "tool": name, "exit": code, "seconds": round(seconds, 2), "flags": flags}
    path = log_path(ctx)
    path.parent.mkdir(parents=True, exist_ok=True)
    ignore_state(ctx.state_dir)
    if path.exists() and path.stat().st_size > MAX_BYTES:
        hio.write_text(path, "\n".join(hio.read_text(path).splitlines()[-KEEP_LINES:]) + "\n")
    with open(path, "ab") as f:
        f.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))


def usage(ctx):
    """도구 이름 → 실행 기록(오래된 것부터). / Runs per tool."""
    out, path = {}, log_path(ctx)
    for line in hio.read_text(path).splitlines() if path.exists() else []:
        try:
            row = json.loads(line)
            out.setdefault(row["tool"], []).append(row)
        except (ValueError, KeyError, TypeError):
            continue
    return out


def review(tools, used, ko=True):
    """[(종류, 도구, 이유)]: fix, bake, remove. 판단은 사람과 AI가 한다. / Suggestions only."""
    out = []
    for name, tool in tools.items():
        runs = used.get(name, [])[-20:]
        bad = sum(1 for r in runs if r.get("exit") != 0)
        if len(runs) >= FAIL_RUNS and bad / len(runs) >= FAIL_RATIO:
            out.append(("fix", name, f"최근 {len(runs)}번 중 {bad}번 실패" if ko else f"{bad} of {len(runs)} runs failed"))
        if len(runs) >= SAME_RUNS:
            for flag in sorted({f for r in runs for f in r.get("flags", [])} - set(tool["cmd"])):
                n = sum(flag in r.get("flags", []) for r in runs)
                if n / len(runs) >= SAME_RATIO:
                    out.append(("bake", name, f"{len(runs)}번 중 {n}번 {flag}를 붙임" if ko else
                                f"{flag} was added in {n} of {len(runs)} runs"))
        try:
            added = datetime.strptime(str(tool.get("added")), "%Y-%m-%d").replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - added).total_seconds()
        except ValueError:
            age = 0
        idle = (seconds_since(runs[-1].get("at")) or 0) if runs else age
        if idle >= UNUSED_DAYS * 86400:
            out.append(("remove", name, f"이 컴퓨터에서 {int(idle // 86400)}일 동안 안 씀" if ko else
                        f"not used on this machine for {int(idle // 86400)} days"))
    return out


KIND = {"fix": {"ko": "고치기", "en": "fix"}, "bake": {"ko": "명령에 넣기", "en": "bake in"},
        "remove": {"ko": "삭제 검토", "en": "consider removing"}}


def find(ctx, args):
    found = sessions.claude.scan(ctx.root, claude_dir=args.claude_dir, moved=args.moved)
    rows = sorted(found.sessions.values(), key=lambda s: s.started.isoformat() if s.started else "")
    data = repeats.collect(rows[-args.last:] if args.last > 0 else rows)
    have = {x for t in load(ctx)["tools"].values() for x in repeats.labels(" ".join(t["cmd"]))}
    data["commands"] = [dict(v, name=k, registered=k in have) for k, v in sorted(
        data["commands"].items(), key=lambda kv: (-kv[1]["count"], kv[0]))
        if v["count"] >= MIN_COUNT and v["sessions"] >= MIN_SESSIONS]
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return 0
    ko = ctx.lang == "ko"
    if not data["sessions"]:
        print("이 프로젝트의 세션 기록이 없습니다." if ko else "No sessions for this project.")
        if found.other_cwd:
            print((f"다른 경로에서 돈 세션 {found.other_cwd}개는 뺐습니다. 폴더를 옮긴 것이면 --moved" if ko else
                   f"{found.other_cwd} sessions ran in another path. If you moved the project, use --moved"))
        return 0
    print((f"세션 {data['sessions']}개, AI 요청 {data['requests']}번" if ko else
           f"{data['sessions']} sessions, {data['requests']} AI requests"))
    s = data["inline_scripts"]
    if ko:
        print(f"그 자리에서 짠 코드 {s['count']}번(세션 {s['sessions']}개). 같은 일을 또 짜면 스크립트로 두고 tools add")
        print("\n되풀이한 명령" if data["commands"] else "\n되풀이한 명령 없음")
    else:
        print(f"Inline scripts: {s['count']} in {s['sessions']} sessions. If one keeps coming back, save it and use tools add")
        print("\nRepeated commands" if data["commands"] else "\nNo repeated commands")
    for c in data["commands"][:15]:
        mark = (" · 등록됨" if ko else " · registered") if c["registered"] else ""
        print((f"  {c['name']}: {c['count']}번 · 세션 {c['sessions']}개 · 실패 {c['failed']}번{mark}" if ko else
               f"  {c['name']}: {c['count']}x · {c['sessions']} sessions · {c['failed']} failed{mark}"))
    return 0


def run(args, ctx):
    ko, action, name = ctx.lang == "ko", args.action, args.name
    cmd = args.extra  # cli가 떼어 둔 '--' 뒤의 인자 / split off by the CLI
    if action == "find":
        return find(ctx, args)
    data = load(ctx)
    tools = data["tools"]
    if action in ("list", "review"):
        used = usage(ctx)
        if action == "review":
            rows = review(tools, used, ko)
            if args.json:
                print(json.dumps([dict(zip(("kind", "tool", "why"), r)) for r in rows], ensure_ascii=False, indent=1))
                return 0
            for kind, tool, why in rows:
                print(f"  [{KIND[kind]['ko' if ko else 'en']}] {tool}: {why}")
            if not rows:
                print("고치거나 뺄 도구가 없습니다." if ko else "Nothing to fix or remove.")
            return 0
        if args.json:
            print(json.dumps({k: dict(v, runs=len(used.get(k, []))) for k, v in tools.items()},
                             ensure_ascii=False, indent=1))
            return 0
        for k, v in sorted(tools.items()):
            print(f"  {k}: {v.get('about', '')}  ({' '.join(v['cmd'])}) · {len(used.get(k, []))}{'번' if ko else 'x'}")
        if not tools:
            print("등록한 도구가 없습니다. `habitree tools find`로 찾아보세요." if ko else
                  "No tools yet. Try `habitree tools find`.")
        return 0
    if not name:
        raise HabitreeError("도구 이름이 필요합니다." if ko else "A tool name is needed.")
    if action == "add":
        if not re.match(r"^\w[\w.-]*$", name) or not cmd:
            raise HabitreeError('habitree tools add <name> --about "…" -- <command>')
        if name in tools and not args.force:
            raise HabitreeError(f"이미 있는 도구: {name} (--force로 덮어씀)" if ko else f"{name} exists (use --force)")
        tools[name] = {"about": args.about, "cmd": cmd, "added": local_date()}
        hio.save_json(ctx.p(TOOLS_REL), data)
        print((f"등록했습니다: {name}. 실행: habitree tools run {name}" if ko else
               f"Added {name}. Run it with: habitree tools run {name}"))
        return 0
    if name not in tools:
        raise HabitreeError((f"없는 도구: {name} (있는 것: {', '.join(sorted(tools)) or '-'})" if ko else
                             f"No such tool: {name} (available: {', '.join(sorted(tools)) or '-'})"))
    if action == "remove":
        del tools[name]
        hio.save_json(ctx.p(TOOLS_REL), data)
        print(f"등록을 해제했습니다: {name}" if ko else f"Unregistered {name}")
        return 0
    start = time.monotonic()
    sys.stdout.flush()
    try:
        code = subprocess.run(_exe(list(tools[name]["cmd"]) + cmd), cwd=str(ctx.root)).returncode
    except OSError as e:
        record(ctx, name, cmd, 127, time.monotonic() - start)
        raise HabitreeError(f"{name}: {e}")
    record(ctx, name, cmd, code, time.monotonic() - start)
    return code
