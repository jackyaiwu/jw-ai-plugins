# GZDC SDLC (`solo`)

仅当工作区存在 `_sdlc/` 目录时生效（完整规范由 `SessionStart` 按需注入）；无 `_sdlc/` 时 100% 静默待命（严禁擅自建 `_sdlc/`），仅在用户明确要求接入时调用 `gzdc-sdlc-init`。
