from __future__ import annotations

import json
import sqlite3
from pathlib import Path


DEFAULT_DB = Path(__file__).resolve().parent / "data" / "dictionary.db"


class DictionaryService:
    """��ѯ��ϴ���Ӣ������Ӣ�ʵ䡣

    ��ѯ����Ѿ��������������򡣽������ֱ��ʹ�� returned JSON-like dict��
    Ҳ����ֻ��ʾ primary_senses���� supplementary_senses �۵�������
    """

    def __init__(self, database: str | Path = DEFAULT_DB):
        self.connection = sqlite3.connect(str(database))
        self.connection.row_factory = sqlite3.Row

    def close(self) -> None:
        self.connection.close()

    def search(self, text: str, direction: str | None = None, limit: int = 8) -> list[dict]:
        normalized = text.strip().casefold()
        if not normalized:
            return []
        args: list[object] = [normalized]
        sql = "SELECT * FROM entries WHERE normalized = ?"
        if direction:
            sql += " AND direction = ?"
            args.append(direction)
        sql += " ORDER BY quality_score DESC, length(word), id LIMIT ?"
        args.append(limit)
        rows = self.connection.execute(sql, args).fetchall()
        return [self._entry(row) for row in rows]

    def search_prefix(self, text: str, direction: str | None = None, limit: int = 20) -> list[dict]:
        normalized = text.strip().casefold()
        if not normalized:
            return []
        args: list[object] = [normalized + "%"]
        sql = "SELECT * FROM entries WHERE normalized LIKE ?"
        if direction:
            sql += " AND direction = ?"
            args.append(direction)
        sql += " ORDER BY quality_score DESC, length(word), id LIMIT ?"
        args.append(limit)
        return [self._entry(row, include_senses=False) for row in self.connection.execute(sql, args)]

    def _entry(self, row: sqlite3.Row, include_senses: bool = True) -> dict:
        entry_id = row["id"]
        senses = []
        if include_senses:
            senses = [dict(item) for item in self.connection.execute(
                "SELECT sense_order,pos,pos_code,definition,translations_json,domains_json FROM senses WHERE entry_id=? ORDER BY sense_order",
                (entry_id,),
            )]
            for sense in senses:
                sense["translations"] = json.loads(sense.pop("translations_json"))
                sense["domains"] = json.loads(sense.pop("domains_json"))
        grouped = {}
        for sense in senses:
            key = sense["pos"] or "������Ϣ"
            grouped.setdefault(key, []).append(sense)
        primary = []
        supplementary = []
        for key, values in grouped.items():
            if row["direction"] == "zh-en":
                primary.extend([s for s in values if not s["domains"]])
                supplementary.extend([s for s in values if s["domains"]])
            elif key == "������Ϣ" or any(s["domains"] for s in values):
                supplementary.extend(values)
            else:
                primary.extend(values)
        forms = [dict(item) for item in self.connection.execute(
            "SELECT relation,form FROM forms WHERE entry_id=? ORDER BY id", (entry_id,)
        )]
        examples = [dict(item) for item in self.connection.execute(
            "SELECT sentence,translation,source_title,source_author,source_type FROM examples WHERE lower(headword)=lower(?)",
            (row["word"],),
        )]
        result = dict(row)
        result["flags"] = json.loads(result.pop("flags_json"))
        result["tags"] = json.loads(result.pop("tags_json"))
        result["senses"] = senses
        result["primary_senses"] = primary
        result["supplementary_senses"] = supplementary
        result["forms"] = forms
        result["examples"] = examples
        return result


if __name__ == "__main__":
    service = DictionaryService()
    try:
        for result in service.search("forest"):
            print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        service.close()

