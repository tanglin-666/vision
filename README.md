# ChatNav MVP

导入式 ChatGPT 对话导航原型。

## 运行

```bash
npm install
npm run dev
```

打开 `http://localhost:8787`。导入接口为 `POST /api/import`，请求体为 `{ "title": "示例", "messages": [{"role":"user","content":"问题"}] }`。

当前版本提供 SQLite/FTS5、对话导入、知识节点、全文搜索和自定义目录基础接口。它不读取 ChatGPT 私有会话，也不控制原生消息滚动。MCP Apps 适配层、AI 目录建议、备份恢复和精确宿主定位保留在后续版本。
