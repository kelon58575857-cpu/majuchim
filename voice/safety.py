"""위기 발화 감지 (수업 W8 하네스의 입력 가드레일 구조).

**감지만 한다.** 감지됐을 때 무엇을 할지(안내 문구, 대화 중단, 보호자 알림)는 음성 엔진이 정하지 않는다 —
plan.md P3 "결정은 코드(앱·대화 엔진), 문장은 AI"와 12장 "위기 발화 감지: 담당·방식 미정"을 따른다.

수업 코드에서 바꾼 점:
- 수업은 "맞았" 같은 낱말 하나로 학대를 감지해 "문제를 맞았어요"까지 잡았다(오탐). 여기서는 "맞고 있" 처럼
  상황이 드러나는 구절만 쓴다. 대신 돌려 말하는 표현은 놓친다 — 정확도(재현율)는 아직 측정하지 않았다.
- 패턴은 코드가 아니라 config/voice.yaml에 둔다. 임시값이며 전문가 검토와 데이터로 보정해야 한다.
"""

import re

from pydantic import BaseModel, ConfigDict


class SafetyConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patterns: dict[str, list[str]]  # 신호 이름 → 정규식 목록


def detect_alerts(text: str, cfg: SafetyConfig) -> list[str]:
    """text에서 걸린 신호 이름 목록(중복 없음, 설정 순서). 걸린 게 없으면 []."""
    return [
        name
        for name, pats in cfg.patterns.items()
        if any(re.search(p, text) for p in pats)
    ]
