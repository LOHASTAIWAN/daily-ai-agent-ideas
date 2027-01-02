---
name: tw-gov-governance-agent-0102
description: 企業級 AI Agent 數位治理與合規稽核工具
---
# 數位治理 Agent 執行指南

## 適用時機
當企業需要對部署的各類 AI Agent 進行安全審查與合規稽核時。

## 執行步驟
1. 掃描 Agent 權限配置清單。
2. 比對企業資安白皮書與合規標準。
3. 發布稽核通過或違規阻斷指令。

## 安全紅線
發現高風險越權行為必須立即強制終止該 Agent 運作。

## 標準輸出格式
```json
{
  "audit_id": "AUD-2027-001",
  "status": "COMPLIANT",
  "risk_level": "LOW",
  "action_required": false
}
```
