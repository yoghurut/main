@echo off
chcp 65001 > nul
if not exist ".git\hooks" (
    echo [오류] .git 폴더가 없습니다. git init을 먼저 실행하세요.
    pause
    exit /b 1
)
copy /Y "pre-commit.sh" ".git\hooks\pre-commit" > nul
echo [완료] 보안 검사(pre-commit)가 정상적으로 설치되었습니다.
chcp 949 > nul
