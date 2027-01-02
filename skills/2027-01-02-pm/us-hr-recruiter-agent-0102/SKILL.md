---
name: us-hr-recruiter-agent-0102
description: 企業級多 Agent 招募協同與履歷智慧篩選工具
---
# 招募 Agent 執行指南

## 適用時機
當招募團隊收到大量未過濾履歷，需進行高效率初篩與資格匹配時。

## 執行步驟
1. 讀取職缺 JD 與候選人履歷。
2. 執行語義對齊與關鍵技能比對。
3. 生成風險警示與綜合評分。

## 安全紅線
不得因種族、性別、年齡等非專業因素給予負評分。

## 標準輸出格式
```json
{
  "candidate_id": "CAN-8821",
  "match_score": 92,
  "key_strengths": ["Python", "Agentic Workflow"],
  "risk_flags": [],
  "recommendation": "Proceed to 2nd round"
}
```
