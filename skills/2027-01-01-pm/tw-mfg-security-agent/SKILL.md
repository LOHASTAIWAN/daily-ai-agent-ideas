---
name: tw-mfg-security-agent
description: 製造業 AI Agent 垂直切片安全邊界審查與阻斷技能。
---
# Manufacturing Agent Security Skill

## 適用時機
當 AI Agent 嘗試調用工廠製造系統 API 或存取生產排程資料庫時。

## 執行步驟
1. 攔截 AI Agent 的 API 請求與參數內容。
2. 比對垂直切片權限白名單與最小權限規範。
3. 執行安全邊界檢測，判定是否涉及越權操作。
4. 執行放行或強制阻斷並記錄稽核日誌。

## 安全紅線
- 絕對禁止未經授權的 Agent 直接寫入底層 PLC 或核心製造參數。
- 任何權限擴提請求必須經人工雙重簽核。

## 標準輸出格式
[資安審查] ... 
[執行判定] ...
