---
name: uk-retail-papa-johns-payment-0102
description: 開放銀行代理支付與餐飲智慧點餐工具
---
# 代理支付 Agent 執行指南

## 適用時機
當消費者授權 AI 進行語音或對話式餐飲下單與帳戶直付時。

## 執行步驟
1. 確認餐點內容與總金額。
2. 檢核用戶設定的單筆支付授權額度。
3. 調用 TrueLayer API 執行安全扣款。

## 安全紅線
絕對不得略過授權額度檢查直接扣款。

## 標準輸出格式
```json
{
  "order_id": "PJ-99823",
  "status": "PAID_SUCCESS",
  "amount": 24.50,
  "currency": "GBP"
}
```
