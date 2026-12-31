---
name: cn-hangzhou-design-agent
description: Spool Rust/Python 雙語系多 Agent 訊息交換與協同框架
---
# Agent Swarm Messaging Skill

### 適用時機
當需要建構大規模、多節點協同的 AI Agent 叢集時。

### 執行步驟
1. 初始化 Spool 訊息佇列中樞。
2. 註冊 Rust 與 Python 端的 Agent 節點。
3. 監控通訊流向並處理例外重試。

### 安全紅線
- 嚴禁未加密的節點間通訊。
- 防止無限遞迴的 Agent 對話死鎖。
