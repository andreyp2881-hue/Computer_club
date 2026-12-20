sk-470d46320a2ec363-fabddb-d91d0552
@echo off
setlocal

REM ====== НАСТРОЙКИ ======
REM Вставь сюда свой ключ OmniRoute
set "ANTHROPIC_AUTH_TOKEN=sk-470d46320a2ec363-fabddb-d91d0552"

REM Вставь сюда Anthropic-compatible endpoint OmniRoute
REM Пример: https://api.omniroute.ai
set ANTHROPIC_BASE_URL=http://localhost:20128

REM Опционально: если gateway не любит experimental betas
set "CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1"

REM Опционально: модель, если твой gateway требует явное имя
set "ANTHROPIC_MODEL=kr/qwen3-coder-next"

echo Starting Claude Code via OmniRoute...
claude

endlocal
