# ChatNav MVP 技术范围

本首版只实现自有数据源能力。

## 已实现

- SQLite 数据库和外键约束
- 对话导入
- 原始消息快照与知识节点分离
- Markdown 一级至四级标题的基础提取
- SQLite FTS5 全文搜索
- 自定义目录和节点引用
- REST API 与独立 HTML UI

## 暂未接入

- ChatGPT 当前会话自动读取
- ChatGPT 原生消息滚动或标题定位
- MCP Apps bridge 的宿主适配
- LLM 自动分类和批量调整
- 备份恢复、版本快照和完整软删除 API

这些接口会通过 src/contracts.ts 作为后续适配边界，不改变核心数据库结构。
