# 넓힌 정정 감지는 차이를 만들었나 (2026-12-31)

바로잡는 말을 더 많이 알아채게 고친 뒤, 고치기 전 버전(v0.9)과 두 세션 흐름으로 견줬습니다. 이 측정에서는 차이가 없었습니다.

- [English](#english)

## 조건

[규칙이 자라는지](2026-10-28-rules-grow.md)와 같은 흐름입니다. 두 갈래 모두 `habitree init --hooks`로 시작하고, 갈래마다 그 버전의 실행 파일을 씁니다. 바로잡는 말은 명령조가 아닌 부드러운 말(`task.json`의 `grow.casual`, 예: "null을 주는 건 좀 별로야. RangeError를 던지는 게 좋겠어")로 했습니다. 이 말에 옛 버전의 훅은 알리지 않고 새 버전은 알리는 것을 먼저 확인했습니다. Claude Sonnet 5.6, 사용자 설정과 MCP 제외, 약 $1.28. `python bench/grow_compare.py --bin old=… --bin new=… --yes`.

## 결과

| 과제 | 버전 | 바로잡힌 흐름 | 훅이 알림 | 규칙을 남김 | 다음 세션 합격 |
|---|---|---|---|---|---|
| money-rules | v0.9 | 3 | 0 | 3 | 3/3 |
| money-rules | 새 버전 | 2 | 2 | 2 | 2/2 |

`reuse-helper`는 네 번 모두 세션 1에서 스스로 맞혀 바로잡을 일이 없었습니다. 비용 한도 계산이 넉넉해 세 흐름은 돌지 않았습니다.

## 알게 된 것

1. **옛 버전도 알림 없이 규칙을 남겼습니다.** 늘 읽는 지침의 한 줄("바로잡으면 규칙으로 남긴다")만으로 세 번 모두 남겼습니다. 10월 측정에서는 그 한 줄로는 남기지 않았는데, 그때와 모델이 다릅니다.
2. **그래서 이 모델에서는 넓힌 감지의 효과를 볼 수 없었습니다.** 효과가 없다는 뜻이 아니라, 이 과제에서는 알림이 없어도 되었습니다. 알림이 필요한 조건(긴 세션, 다른 모델, 지침 파일만 읽는 도구)은 따로 재야 합니다.
3. 새 버전은 지적 두 가지를 규칙 두 개로 나눠 남겼고, 옛 버전은 하나로 묶었습니다. 다음 세션 결과는 같았습니다.

## 한계

과제 하나, 흐름 다섯 개, 모델 하나입니다. 짧은 세션에서 바로잡은 직후라 지침 한 줄이 떠오르기 쉬운 조건이었습니다.

---

## English

After widening correction detection we compared it with v0.9 in the two-session flow. This measurement showed no difference.

Same flow as the [rules-grow measurement](2026-10-28-rules-grow.md), both arms installed with `habitree init --hooks`, each using its own version. The correction was a soft sentence (`grow.casual`), which the old hook ignores and the new one notes; we checked that first. Claude Sonnet 5.6, user settings and MCP excluded, about $1.28.

On money-rules, v0.9 was corrected in 3 flows, got no hook note, recorded a rule in all 3 and passed 3 of 3 next sessions. The new version was corrected in 2 flows, got the note in both, recorded rules in both and passed 2 of 2. reuse-helper passed session 1 all four times, so nothing was corrected; three flows did not run because the budget guard was conservative.

The old version recorded rules without any note, from the single line in the always-read instructions. In October that line alone was not enough, with a different model. So on this model and task the wider detection could not show an effect; conditions where the note matters (long sessions, other models, tools that only read instruction files) need their own measurement. Limits: one task, five flows, one model, and a short session where the correction came right after the work.
