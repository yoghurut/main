#!/bin/sh
echo "[보안 검사] 커밋 전 개인정보 및 비밀번호 스캔 중..."
DIFF=$(git diff --cached -U0)

if echo "$DIFF" | grep -iE "(password|passwd|secret|api_key|apikey|access_token|private_key)[[:space:]]*[:=][[:space:]]*['\"]?[A-Za-z0-9_\-\.]{6,}" > /dev/null; then
    echo "[차단됨] 코드 내에 비밀번호 또는 API 키 의심 문자열이 포함되어 있습니다!"
    exit 1
fi

if echo "$DIFF" | grep -E "[0-9]{6}-[1-4][0-9]{6}" > /dev/null; then
    echo "[차단됨] 주민등록번호 형식의 개인정보가 감지되었습니다!"
    exit 1
fi

if echo "$DIFF" | grep -E "010-[0-9]{4}-[0-9]{4}" > /dev/null; then
    echo "[차단됨] 휴대폰 번호(010-XXXX-XXXX)가 감지되었습니다!"
    exit 1
fi

echo "[통과] 민감한 개인정보가 발견되지 않았습니다."
exit 0
