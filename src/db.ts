import Database from "better-sqlite3";
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
export type InputMessage={id?:string;role:string;content:string;parentId?:string;sequence?:number};
const newId=()=>crypto.randomUUID();
export class ChatNavDb{
 private db:Database.Database;
 constructor(file=process.env.CHATNAV_DB??"data/chatnav.db"){
  fs.mkdirSync(path.dirname(file),{recursive:true});
  this.db=new Database(file);this.db.pragma("foreign_keys = ON");
  this.db.exec(`CREATE TABLE IF NOT EXISTS conversations(conversation_id TEXT PRIMARY KEY,title TEXT NOT NULL,source TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
  CREATE TABLE IF NOT EXISTS messages(message_id TEXT PRIMARY KEY,conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,parent_message_id TEXT,sequence_no INTEGER NOT NULL,role TEXT NOT NULL,content_markdown TEXT NOT NULL,source_ref TEXT,created_at TEXT NOT NULL,UNIQUE(conversation_id,sequence_no));
  CREATE TABLE IF NOT EXISTS knowledge_nodes(node_id TEXT PRIMARY KEY,conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,node_type TEXT NOT NULL,title TEXT NOT NULL,summary TEXT NOT NULL,message_id TEXT REFERENCES messages(message_id),created_at TEXT NOT NULL,deleted_at TEXT);
  CREATE TABLE IF NOT EXISTS directories(directory_id TEXT PRIMARY KEY,title TEXT NOT NULL,kind TEXT NOT NULL CHECK(kind IN ('original','custom')),created_at TEXT NOT NULL,updated_at TEXT NOT NULL,deleted_at TEXT);
  CREATE TABLE IF NOT EXISTS directory_nodes(directory_id TEXT NOT NULL REFERENCES directories(directory_id) ON DELETE CASCADE,node_id TEXT NOT NULL REFERENCES knowledge_nodes(node_id) ON DELETE CASCADE,parent_node_id TEXT,sort_order INTEGER NOT NULL DEFAULT 0,note TEXT NOT NULL DEFAULT '',deleted_at TEXT,PRIMARY KEY(directory_id,node_id));
  CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5(entity_id UNINDEXED,entity_type UNINDEXED,title,body);`);
 }
 importConversation(title:string,messages:InputMessage[],source="import"){const now=new Date().toISOString(),conversationId=newId();const tx=this.db.transaction(()=>{this.db.prepare("INSERT INTO conversations VALUES (?,?,?,?,?)").run(conversationId,title,source,now,now);const ins=this.db.prepare("INSERT INTO messages VALUES (?,?,?,?,?,?,?,?)"),node=this.db.prepare("INSERT INTO knowledge_nodes VALUES (?,?,?,?,?,?,?,?)"),idx=this.db.prepare("INSERT INTO search_index VALUES (?,?,?,?)");messages.forEach((m,i)=>{const mid=m.id??newId();ins.run(mid,conversationId,m.parentId??null,m.sequence??i,m.role,m.content,`import:${i}`,now);const title=(m.content.match(/^#{1,4}\\s+(.+)$/m)?.[1]??m.content.split("\\n")[0]).slice(0,160),nid=newId();node.run(nid,conversationId,m.role==="user"?"question":"answer",title,m.content.slice(0,500),mid,now,null);idx.run(nid,"node",title,m.content);});});tx();return conversationId;}
 search(q:string){return this.db.prepare("SELECT entity_id,entity_type,title,snippet(search_index,3,'<mark>','</mark>','…',12) AS snippet FROM search_index WHERE search_index MATCH ? ORDER BY rank LIMIT 50").all(q) as unknown[];}
 listDirectories(){return this.db.prepare("SELECT * FROM directories WHERE deleted_at IS NULL ORDER BY updated_at DESC").all();}
 createDirectory(title:string){const now=new Date().toISOString(),directoryId=newId();this.db.prepare("INSERT INTO directories VALUES (?,?,?,?,?,?)").run(directoryId,title,"custom",now,now,null);return{directoryId,title};}
 addNode(directoryId:string,nodeId:string,note=""){this.db.prepare("INSERT OR REPLACE INTO directory_nodes(directory_id,node_id,note) VALUES (?,?,?)").run(directoryId,nodeId,note);return true;}
 listNodes(){return this.db.prepare("SELECT * FROM knowledge_nodes WHERE deleted_at IS NULL ORDER BY created_at DESC").all();}
}