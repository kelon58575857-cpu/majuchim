-- 앱 측정 시각 칸을 BIGINT로 바꾼다 (한 번 실행)
--
-- 왜:   Postgres integer는 약 21억까지라 앱 시각(ms epoch, 약 1.7조)이 들어가지 않는다.
--       #23에서 기록 구조를 BIGINT로 바꿨지만, 11월 Supabase 리허설 때 만든 turn_event 표가
--       남아 있으면 그 표의 칸은 integer 그대로다. 칸 이름은 다 있으니 앱 기록이 저장될 때마다
--       실패한다. 엔진은 이 상태를 알아보고 시작하지 않는다 (#25, plan.md 7-4 DB 규칙 5).
-- 언제: 12월 1주 Supabase 전환 전에. 개발용 · 시범용 프로젝트에서 각각 한 번.
-- 어디서: Supabase 대시보드 → SQL Editor에 이 파일 내용을 붙여 넣고 실행.
-- 여러 번 실행해도 된다: 표가 없으면 아무것도 하지 않고, 이미 BIGINT면 그대로 둔다.
-- 기존 기록은 그대로 남는다 (integer 값은 BIGINT에 그대로 들어간다).

-- 1. 지금 칸 종류 확인 (integer면 2를 실행, bigint면 할 일 없음, 결과가 없으면 표가 없음)
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'turn_event'
  AND column_name IN ('client_npc_output_end', 'client_user_input_start')
ORDER BY column_name;

-- 2. BIGINT로 바꾸기
BEGIN;
ALTER TABLE IF EXISTS public.turn_event
    ALTER COLUMN client_npc_output_end TYPE BIGINT,
    ALTER COLUMN client_user_input_start TYPE BIGINT;
COMMIT;

-- 3. 다시 확인 (둘 다 bigint여야 한다)
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'turn_event'
  AND column_name IN ('client_npc_output_end', 'client_user_input_start')
ORDER BY column_name;
