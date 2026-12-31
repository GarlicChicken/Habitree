# 되풀이하는 일을 도구로

`tools`는 되풀이하는 명령을 찾아 도구로 두고, 쓴 기록을 보며 다듬고, 안 쓰는 것은 덜어내게 돕습니다.

- [English](#english)

## tools

| 명령 | 하는 일 |
|---|---|
| `tools find` | 세션 기록에서 되풀이한 명령(5번 이상, 세션 2개 이상)과 그 자리에서 짠 코드의 수를 셉니다 |
| `tools add <이름> --about "…" -- <명령>` | 명령을 `.habitree/tools.json`에 등록합니다 |
| `tools run <이름> [인자]` | 셸 없이 프로젝트 폴더에서 실행합니다 |
| `tools review` | 자주 실패하는 도구, 늘 같은 옵션을 붙이는 도구, 60일 넘게 안 쓴 도구를 알려 줍니다 |
| `tools remove <이름>` | 등록만 해제합니다. 스크립트 파일은 그대로 둡니다 |

`review`는 제안만 합니다. 도구가 말없이 바뀌면 다른 작업이 깨져도 까닭을 찾기 어렵기 때문입니다. 등록을 바꿀 때는 `add --force`를 씁니다.

프로젝트를 옮기며 세션 기록도 함께 옮겼다면 `tools find --moved`가 옛 경로에서 돈 세션까지 셉니다.

기록은 이 컴퓨터 안에서만 읽습니다. `find`는 프로그램 이름과 하위 명령 또는 스크립트 이름까지만 보여 주고, `run`은 종료 코드, 시간, 옵션 이름만 `.habitree/state/tools.jsonl`에 남깁니다. 옵션의 값은 비밀일 수 있어 남기지 않습니다.

## rules asks: 매번 다시 말하던 요청

"짧게 대답만", "주소를 알려 줘"처럼 세션마다 다시 말하게 되는 요청이 있습니다. 결과물을 바로잡는 말이 아니라서 그 자리에서는 규칙으로 남지 않고, 다음 세션에서 또 말하게 됩니다. 캐시에 빗대면 되풀이되는 미스입니다.

`habitree rules asks`는 세션 기록에서 세 개 이상의 세션에 나온 말 조각을 찾아 보여 줍니다. 모델을 부르지 않습니다. 흔한 말도 섞여 나오므로 후보일 뿐이고, 고른 것만 `rules add --scope work --aspect process`로 올립니다. 올린 뒤에는 다른 규칙과 같습니다. 다음 세션부터 지침에 실리고, 반대로 말하면 `rules edit`로 고치고, 필요 없어지면 `rules retire`로 뺍니다.

한 프로젝트의 세션 10개에서는 "짧게 대답만"이 7개 세션에 20번으로 맨 위에 나왔습니다. 이렇게 올린 규칙이 되풀이를 실제로 줄이는지는 아직 재지 않았습니다.

사람이 친 글에서 두세 낱말의 조각만, 여러 세션에 나온 것만 화면에 보이고 어디에도 저장하지 않습니다.

## verify: 다시 돌리지 않게

검증이 실패하면 원인으로 보이는 줄과 끝 줄을 40줄까지 보여 주고, 더 길면 전체 출력을 `.habitree/state/logs/`에 남깁니다. 원인을 보려고 같은 시험을 또 돌리지 않게 하려는 것입니다.

두 기능이 비용을 줄이는지는 아직 재지 않았습니다. 함께 만들었던 '한 번에 보고 고치는' 명령은 [재 보고](../../bench/2026-12-31-fewer-trips.md) 뺐습니다.

---

## English

`tools` finds commands that repeat, keeps them as tools, improves them from usage, and drops what nobody uses.

`find` counts repeated commands (5 or more times over 2 or more sessions) and inline scripts; `--moved` includes sessions run before the project moved. `add` registers a command in `.habitree/tools.json`, `run` runs it without a shell in the project folder, and `remove` only unregisters it. `review` points out tools that often fail, always get the same option, or have not been used for 60 days. It only suggests, because a tool that changes silently makes other breakage hard to trace.

Transcripts are read on this machine only. `find` shows program names with a subcommand or script name, and `run` records exit code, time and option names, never option values.

`habitree rules asks` lists short phrases the user repeated in three or more sessions, such as "keep it short": requests that are not corrections, so they never became rules and had to be said again. No model is called, common words are mixed in, and only the ones you choose become rules with `rules add --scope work --aspect process`. Only two- or three-word pieces seen in several sessions are shown, and nothing is stored. Whether such rules reduce the repetition is not measured yet.

When `verify` fails it shows up to 40 lines: likely causes and the tail. Longer output is saved in full under `.habitree/state/logs/`, so the same tests need not be rerun just to see the cause.

We have not yet measured whether these two save cost. Commands for reading and editing many places at once were built alongside them, [measured](../../bench/2026-12-31-fewer-trips.md), and dropped.
