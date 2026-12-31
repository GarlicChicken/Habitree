"""되풀이 찾기: 세션 기록에서 도구로 만들 만한 명령을 센다. / Find repeated work.

명령 원문은 내보내지 않는다. 프로그램 이름과 하위 명령(또는 스크립트 파일 이름)까지만 남긴다.
되풀이한 요청(asks)은 사람이 친 글에서 세 낱말까지의 조각만, 여러 세션에 나온 것만 화면에 보인다(저장하지 않음).
"""
import re
from collections import defaultdict

from .model import read_only_shell, table

RUNNERS = {"git", "npm", "npx", "pnpm", "yarn", "bun", "uv", "uvx", "gh", "python", "python3", "py", "node", "deno",
           "go", "cargo", "make", "docker", "dotnet", "bash", "sh"}
PLAIN = {"cd", "echo", "export", "set", "for", "do", "done", "if", "then", "else", "fi", "while", "true", "sleep",
         "printf", "test", "curl", "import", "from", "print", "def", "source", "mkdir", "cp", "mv", "rm", "touch", "sed", "awk", "xargs", "tr", "git add"}


def _program(word):
    name = re.split(r"[\\/]", word.strip("'\""))[-1]
    return re.sub(r"\.(exe|cmd|bat)$", "", name, flags=re.I)


def labels(command):
    """명령 한 줄 → 이름표 묶음('npm test', 'python build.py'). 인자는 남기지 않는다. / Command labels."""
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1.*?\n\s*\2(?=\n|$)", " <<", command or "", flags=re.S)
    text = re.sub(r"'[^']*'|\"[^\"]*\"", lambda m: m.group(0)[1:-1] if re.match(r"^['\"][\w./\\ -]+['\"]$", m.group(0))
                  and " " not in m.group(0) else "''", text)
    out = set()
    for part in re.split(r"&&|\|\||;|\n|\|", text):
        words = part.split()
        while words and re.match(r"^\w+=", words[0]):
            words = words[1:]
        if not words or not re.match(r"^[\w.:/\\+-]+$", words[0]):
            continue
        name = _program(words[0])
        if not re.match(r"^[A-Za-z_][\w.+-]*$", name) or re.match(r"^[A-Z][A-Za-z]+-[A-Z]", name):
            continue  # 이어진 줄의 옵션, 경로 조각, PowerShell 내장 명령
        if name in RUNNERS:
            rest = words[1:]
            if name.startswith("py") and rest[:1] == ["-m"]:
                rest = rest[1:]
            while name.startswith("py") and rest[:1] in (["-X"], ["-W"]):  # 값을 따로 받는 옵션
                rest = rest[2:]
            sub = next((w for w in rest if not w.startswith("-")), "")
            if rest[:1] in (["-c"], ["-e"], ["-"]) or not re.match(r"^[\w.:/\\@+-]+$", sub):
                continue  # 한 번 쓰는 코드는 따로 센다
            name += " " + _program(sub)
        if name not in PLAIN and not read_only_shell(name):
            out.add(name)
    return out


def collect(rows):
    """세션 목록 → 개수들. / Counts over sessions."""
    inline = table()["inline_script"]
    cmds = defaultdict(lambda: {"count": 0, "failed": 0, "sessions": set()})
    scripts = {"count": 0, "sessions": set()}
    requests = 0
    for ses in rows:
        requests += len(ses.requests)
        for c in ses.calls.values():
            text = c.command()
            if not text:
                continue
            if any(x in text for x in inline):
                scripts["count"] += 1
                scripts["sessions"].add(ses.id)
            for name in labels(text):
                row = cmds[name]
                row["count"] += 1
                row["failed"] += bool(c.error)
                row["sessions"].add(ses.id)

    def flat(d):
        return dict(d, sessions=len(d["sessions"]))
    return {"sessions": len(rows), "requests": requests,
            "inline_scripts": flat(scripts), "commands": {k: flat(v) for k, v in cmds.items()}}


def asks(rows, min_sessions=3, limit=20):
    """여러 세션에서 사람이 되풀이한 말 조각(두세 낱말, 짧은 메시지는 통째로). 매번 다시 말해야 했던 요청의 후보다.
    흔한 말도 섞여 나오므로 무엇을 규칙으로 올릴지는 사람과 AI가 고른다. / Phrases a person repeated across sessions."""
    count, where = defaultdict(int), defaultdict(set)
    for ses in rows:
        for _ts, text, _order in ses.human:
            text = re.sub(r"(?s)<([\w-]+)>.*?</\1>", " ", text)       # 편집기가 붙인 꼬리표
            text = re.sub(r"\S*[\\/]\S*|\S+\.\w{1,5}\b|\d[\d.,:-]*", " ", text)  # 경로, 파일 이름, 숫자
            words = re.sub(r"[^\w\s]", " ", text).split()
            grams = {" ".join(words[i:i + n]) for n in (2, 3) for i in range(len(words) - n + 1)}
            if len(words) <= 3:
                grams.add(" ".join(words))
            for g in grams:
                if len(g) >= 4 and sum(len(w) >= 2 for w in g.split()) >= min(2, len(g.split())):
                    count[g] += 1
                    where[g].add(ses.id)
    rows = sorted(((len(where[g]), count[g], g) for g in count if len(where[g]) >= min_sessions), reverse=True)
    kept = []
    for n, c, g in rows:  # 같은 말의 더 길거나 짧은 조각은 하나만
        if not any(k["sessions"] == n and (g in k["phrase"] or k["phrase"] in g) for k in kept):
            kept.append({"phrase": g, "count": c, "sessions": n})
    return kept[:limit]
