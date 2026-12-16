export const mcpToolContract = {
  import_conversation: { input: { title: "string", messages: "InputMessage[]" }, readOnly: false },
  search_knowledge: { input: { query: "string" }, readOnly: true },
  list_knowledge_nodes: { input: {}, readOnly: true },
  create_directory: { input: { title: "string" }, readOnly: false },
  add_node_to_directory: { input: { directoryId: "string", nodeId: "string", note: "string?" }, readOnly: false }
} as const;

// This contract is the seam for the MCP Apps adapter after host validation.
