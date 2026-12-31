# 한 번에 보고 고치는 명령은 이득이 있나 (2026-12-31)

여러 파일을 한 번에 보는 `look`과 한 번에 고치는 `patch`를 만들어 쟀습니다. 비용을 줄이지 못해 Habitree에 넣지 않았습니다.

- [English](#english)

## 조건

| 항목 | 값 |
|---|---|
| 과제 | `multi-edit`: 파일 8개의 호출에서 인자 이름과 단위를 바꾸기(Python). `json-fix`: 약 127KB JSON에서 합계가 틀린 회차 4개만 고치기 |
| 갈래 | without: 과제만 / with: 두 명령을 알려 주는 스킬 / told: CLAUDE.md에서 두 명령을 쓰라고 함 |
| 모델과 반복 | Claude Sonnet 5.6, 갈래마다 7번, 모두 42번(약 $3.20) |
| 격리 | 사용자 설정과 MCP를 빼고, 실행마다 작업 폴더와 임시 폴더를 나눔. Windows 한 대, 동시에 6개 |

## 결과

대괄호는 without 대비 변화의 95% 부트스트랩 구간입니다.

| 과제 | 갈래 | 합격 | 명령을 쓴 실행 | 비용 | without 대비 비용 | 왕복 |
|---|---|---|---|---|---|---|
| multi-edit | without | 7/7 | 0 | $0.082 | | 4.3 |
| multi-edit | with | 7/7 | 3 | $0.087 | +5% [-1, +12] | 4.7 |
| multi-edit | told | 7/7 | 7 | $0.086 | +5% [+1, +9] | 3.9 |
| json-fix | without | 7/7 | 0 | $0.066 | | 4.0 |
| json-fix | with | 7/7 | 1 | $0.064 | -3% [-7, 0] | 4.1 |
| json-fix | told | 7/7 | 7 | $0.074 | +12% [+7, +18] | 4.7 |

## 알게 된 것

1. **AI가 이미 묶어서 일합니다.** 도구가 없어도 셸 명령 하나로 여러 파일을 읽고, 짧은 스크립트로 고치고 확인까지 했습니다. 줄일 왕복이 거의 없었습니다.
2. **많이 나온다고 낭비는 아닙니다.** 세션 기록에 즉석 코드가 492번 있어서 도구로 바꾸면 아낄 것이라 봤지만, 그 코드는 이미 싼 방법이었습니다.
3. **알려 주는 데도 값이 듭니다.** 스킬이나 지침을 읽고 새 형식에 맞춰 쓰는 비용이 아낀 것보다 컸습니다. json-fix의 with는 7번 중 1번만 명령을 썼으므로 -3%는 도구의 효과로 볼 수 없습니다.

## 한계

작은 과제 두 개와 모델 하나입니다. 더 큰 저장소, 긴 세션, 다른 모델에서는 다를 수 있습니다. 두 과제 모두 without이 전부 합격해서, 정답률을 높이는지는 볼 수 없었습니다.

---

## English

We built `look` (read many places in one call) and `patch` (edit many files, all or nothing), measured them, and left them out because they did not cut cost.

Two tasks: change an argument's name and unit across 8 files, and fix 4 wrong totals in a 127 KB JSON file. Three arms: without; with a skill describing the commands; told in CLAUDE.md to use them. Claude Sonnet 5.6, 7 runs each, 42 in all (about $3.20), user settings and MCP excluded, separate work and temp folders, one Windows machine, 6 runs at a time.

All 42 runs passed. Cost against without (95% bootstrap interval): multi-edit with +5% [-1, +12], told +5% [+1, +9]; json-fix with -3% [-7, 0], told +12% [+7, +18]. In the with arm the commands were used in 3 of 7 and 1 of 7 runs, so its json-fix figure is not an effect of the tools.

The agent already batches: it reads many files in one shell command and edits and checks with a short script. Frequent inline scripts in our transcripts looked like waste but were already the cheap way, and reading instructions for a new format cost more than it saved.

Limits: two small tasks and one model; larger repositories, long sessions or other models may differ. Every baseline run passed, so these tasks cannot show an effect on correctness.
