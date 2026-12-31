---
name: uk-london-retail-agent
description: Papa Johns UK AI 點餐與開放銀行直付代理
---
# UK Retail Payment Agent Skill

### 適用時機
當消費者透過對話進行餐飲下單並選擇直接從銀行帳戶扣款時。

### 執行步驟
1. 解析用戶自然語言訂單並確認庫存與價格。
2. 引導用戶進行 Open Banking 授權驗證。
3. 調用支付 API 完成扣款並生成出單通知。

### 安全紅線
- 絕對禁止在未獲用戶雙重確認前發起銀行扣款。
- 所有交易紀錄必須符合 UK FCA 規範。
