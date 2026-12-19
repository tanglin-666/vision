from __future__ import annotations

import html
import json
import re
import sqlite3
import struct
import unicodedata
import zlib
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parent
DICT_ROOT = Path(r"D:\Chatpgt_app\TinyTrans")
MDX_PATH = DICT_ROOT / "����Ӣ���ֵ���ǿ��.mdx"
CEDICT_PATH = DICT_ROOT / "cc-cedict-stardict-1.2" / "data" / "cedict_ts.u8"
OUT_DIR = ROOT / "data"
DB_PATH = OUT_DIR / "dictionary.db"

POS_MAP = {
    "n": "����", "v": "����", "vt": "���ﶯ��", "vi": "�����ﶯ��",
    "adj": "���ݴ�", "a": "���ݴ�", "adv": "����", "prep": "���",
    "pron": "����", "conj": "����", "interj": "��̾��", "int": "��̾��",
    "num": "����", "art": "�ڴ�", "aux": "������", "modal": "��̬����",
    "abbr": "��д", "det": "�޶���", "phrase": "����",
}
POS_RE = re.compile(r"^(n|v|vt|vi|adj|a|adv|prep|pron|conj|interj|int|num|art|aux|modal|abbr|det|phrase)\.\s*(.*)$", re.I)
DOMAIN_RE = re.compile(r"\[([^\]]+)\]")
HTML_RE = re.compile(r"<[^>]+>")
META_RE = re.compile(r"`2``4`(.*?)`2`")


def normalize_text(value: str) -> str:
    value = html.unescape(value)
    value = HTML_RE.sub(" ", value)
    value = value.replace("\r", " ").replace("\n", " ")
    value = re.sub(r"\s+", " ", value)
    return value.strip(" \t\u3000;��")


def normalize_key(value: str) -> str:
    return unicodedata.normalize("NFKC", value).strip().casefold()


def split_translations(value: str) -> list[str]:
    value = normalize_text(value)
    if not value:
        return []
    parts = re.split(r"\s*[,����;��]\s*", value)
    result = []
    seen = set()
    for part in parts:
        part = part.strip(" \t\u3000")
        if part and part not in seen:
            result.append(part)
            seen.add(part)
    return result


def read_mdx_records(path: Path):
    """Yield (headword, body) from the record section of an MDX file."""
    with path.open("rb") as fh:
        header_size_raw = fh.read(4)
        if len(header_size_raw) != 4:
            raise ValueError("MDX header is incomplete")
        header_size = struct.unpack(">I", header_size_raw)[0]
        fh.seek(header_size, 1)
        fh.read(4)  # header checksum
        key_header = struct.unpack(">5Q", fh.read(40))
        # The MDX key header is followed by a checksum and the key data.
        # In this dictionary the final two values describe that data area.
        key_data_size = key_header[3] + key_header[4]
        fh.seek(4 + key_data_size, 1)
        record_header = struct.unpack(">4Q", fh.read(32))
        record_block_count = record_header[0]
        blocks = [struct.unpack(">2Q", fh.read(16)) for _ in range(record_block_count)]
        for compressed_size, _ in blocks:
            block = fh.read(compressed_size)
            if block[:4] != b"\x02\x00\x00\x00":
                raise ValueError("Unsupported MDX compression block")
            # Strict UTF-8 decoding prevents silent insertion of replacement characters.
            payload = zlib.decompress(block[8:]).decode("utf-8")
            for raw in payload.split("\x00"):
                if not raw.startswith("`1`"):
                    continue
                item = raw[3:]
                if "`2`" not in item:
                    continue
                head, body = item.split("`2`", 1)
                yield head.strip(), body


def parse_frequency(text: str):
    match = re.search(r"\((?:[^\d()]*)?(\d+)/(\d+)\)", text)
    if not match:
        return None, None
    return int(match.group(1)), int(match.group(2))


def parse_mdx_entry(word: str, body: str) -> dict:
    phonetic = None
    phonetic_match = re.search(r"`3`(.*?)(?:`4`|`2`)", body, flags=re.S)
    if phonetic_match:
        phonetic = normalize_text(phonetic_match.group(1)).strip("[] '\"") or None
    metadata = [normalize_text(item) for item in META_RE.findall(body)]
    clean_body = META_RE.sub("\n", body)
    clean_body = re.sub(r"`\d`", "", clean_body)
    senses = []
    tags = set()
    for raw_line in clean_body.splitlines():
        line = normalize_text(raw_line)
        if not line or line == phonetic:
            continue
        if line.startswith("-K") or re.search(r"\s-K[1-5]\b", line) or re.match(r"^\([^)]*\d+/\d+\)$", line):
            continue
        if line.startswith("["):
            domains = DOMAIN_RE.findall(line)
        else:
            domains = []
        for domain in domains:
            tags.add(domain)
        line_without_tags = DOMAIN_RE.sub("", line).strip()
        match = POS_RE.match(line_without_tags)
        if match:
            pos_code, definition = match.groups()
        else:
            pos_code, definition = None, line_without_tags
        definition = normalize_text(definition)
        if definition:
            senses.append({
                "pos": POS_MAP.get(pos_code.lower()) if pos_code else None,
                "pos_code": pos_code.lower() if pos_code else None,
                "definition": definition,
                "translations": split_translations(definition),
                "domains": domains,
            })
    forms = []
    for item in metadata:
        if item.startswith("ʱ̬:"):
            forms.extend({"relation": "inflection", "form": x.strip()} for x in item[3:].split(",") if x.strip())
        elif item.startswith("����:"):
            forms.extend({"relation": "comparison", "form": x.strip()} for x in item[3:].split(",") if x.strip())
        elif item.startswith("ԭ��:"):
            match = re.search(r"��\s+(.+?)\s+��", item)
            if match:
                forms.append({"relation": "lemma", "form": match.group(1).strip()})
    exam_tags = []
    exam_match = re.search(r"\(([^()]*?(?:��ѧ|�и�|��|��|��|��|��|��|ר��|ר��)[^()]*)\s+\d+/\d+\)", " ".join(metadata))
    if exam_match:
        exam_tags = [x for x in re.findall(r"��ѧ|�и�|����|����|����|�ļ�|����|�и�|��˼|ר��|ר��|�߿�", exam_match.group(1))]
    collins = None
    if phonetic_match:
        marker = re.search(r"`4`-([K]?)([1-5])", body)
        if marker and marker.group(2):
            collins = int(marker.group(2)) if not marker.group(1) else int(marker.group(2))
    coca, bnc = parse_frequency(" ".join(metadata))
    flags = set()
    if "����" in tags:
        flags.add("network")
    if "����" in tags or "����" in tags:
        flags.add("proper_noun")
    if "����" in tags or "ٵ��" in tags:
        flags.add("informal")
    if not senses:
        flags.add("empty_definition")
    score = 20
    score += 8 if phonetic else 0
    score += 5 if senses and any(s["pos"] for s in senses) else 0
    score += 5 if exam_tags else 0
    score += 3 if coca is not None else 0
    score -= 8 if "network" in flags else 0
    score -= 4 if "proper_noun" in flags else 0
    score -= 5 if "empty_definition" in flags else 0
    return {
        "word": word,
        "normalized": normalize_key(word),
        "direction": "en-zh",
        "phonetic": phonetic,
        "senses": senses,
        "forms": forms,
        "tags": sorted(tags | set(exam_tags)),
        "flags": sorted(flags),
        "coca_rank": coca,
        "bnc_rank": bnc,
        "collins": collins,
        "quality_score": score,
        "source": "ECDICT 2017-06-03",
    }


PINYIN_MARKS = {
    "a": ["��", "��", "��", "��"], "e": ["��", "��", "��", "��"],
    "i": ["��", "��", "��", "��"], "o": ["��", "��", "��", "��"],
    "u": ["��", "��", "��", "��"], "v": ["��", "��", "��", "��"],
}


def numeric_pinyin_to_tone(value: str) -> str:
    out = []
    for syllable in value.split():
        m = re.match(r"^([a-z��:]+)([1-5])$", syllable, re.I)
        if not m:
            out.append(syllable)
            continue
        base, tone = m.group(1).lower().replace(":", "��"), int(m.group(2))
        if tone == 5:
            out.append(base)
            continue
        target = None
        for vowel in "a e o i u ��".split():
            if vowel in base:
                target = vowel
                break
        if target is None:
            out.append(base)
            continue
        out.append(base.replace(target, PINYIN_MARKS[target][tone - 1], 1))
    return " ".join(out)


def parse_cedict(path: Path):
    pattern = re.compile(r"^(\S+)\s+(\S+)\s+\[(.*?)\]\s+/(.*)/\s*$")
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            if not line.strip() or line.startswith("#"):
                continue
            match = pattern.match(line)
            if not match:
                continue
            traditional, simplified, numeric, definitions = match.groups()
            raw_senses = [x.strip() for x in definitions.split("/") if x.strip()]
            tags = set()
            senses = []
            for definition in raw_senses:
                domains = []
                if definition.startswith("("):
                    marker = re.match(r"^\(([^)]+)\)\s*", definition)
                    if marker:
                        domains.append(marker.group(1))
                        tags.add(marker.group(1))
                senses.append({
                    "pos": None,
                    "pos_code": None,
                    "definition": definition,
                    "translations": [definition],
                    "domains": domains,
                })
            if any("CL:" in s["definition"] for s in senses):
                tags.add("����")
            if any("variant of" in s["definition"] for s in senses):
                tags.add("������")
            if any("surname" in s["definition"] for s in senses):
                tags.add("����")
            yield {
                "word": simplified,
                "normalized": normalize_key(simplified),
                "traditional": traditional,
                "direction": "zh-en",
                "phonetic": numeric_pinyin_to_tone(numeric),
                "phonetic_numeric": numeric,
                "senses": senses,
                "forms": [],
                "tags": sorted(tags),
                "flags": [],
                "quality_score": 28 + min(len(senses), 5),
                "source": "CC-CEDICT 2022-12-13",
            }


EXAMPLES = [
    ("best", "It was the best of times, it was the worst of times.", "������õ�ʱ����Ҳ�����ʱ����", "A Tale of Two Cities", "Charles Dickens", "classic_public_domain"),
    ("call", "Call me Ishmael.", "������ʵ������", "Moby-Dick", "Herman Melville", "classic_public_domain"),
    ("question", "To be, or not to be, that is the question.", "���滹�ǻ�������һ�����⡣", "Hamlet", "William Shakespeare", "classic_public_domain"),
    ("years", "Four score and seven years ago our fathers brought forth on this continent a new nation.", "��ʮ����ǰ�����ǵ��ȱ�����Ƭ��½�Ͻ�����һ���¹��ҡ�", "Gettysburg Address", "Abraham Lincoln", "speech_public_domain"),
    ("truths", "We hold these truths to be self-evident.", "������Ϊ��Щ�����ǲ��Զ����ġ�", "Declaration of Independence", "Thomas Jefferson", "speech_public_domain"),
    ("forest", "The forest canopy reduced the amount of direct sunlight reaching the ground.", "ɭ�ֹڲ�����˵�������ֱ�����⡣", "Editorial scientific example", "Dictionary editorial team", "scientific_example"),
    ("remote sensing", "Remote sensing can reveal changes in forest cover over time.", "ң�п��Խ�ʾɭ�ָ�����ʱ��ı仯��", "Editorial scientific example", "Dictionary editorial team", "scientific_example"),
    ("analysis", "The analysis compared the two measurements after removing invalid pixels.", "��ȥ����Ч��Ԫ�󣬷����Ƚ���������������", "Editorial scientific example", "Dictionary editorial team", "scientific_example"),
    ("run", "The program will run a quality check before exporting the results.", "������ڵ������ǰ����������顣", "Editorial technical example", "Dictionary editorial team", "technical_example"),
    ("bank", "The field team worked along the river bank after the storm.", "�������Ұ��С�����źӰ���չ������", "Editorial general example", "Dictionary editorial team", "general_example"),
    ("truth", "It is a truth universally acknowledged that a single person in possession of a good fortune must be in want of a wife.", "����һ�����ϵ���ʵ��ӵ�вƲ��ĵ�����ʿ��Ȼ��Ҫһλ���ӡ�", "Pride and Prejudice", "Jane Austen", "classic_public_domain"),
    ("curious", "Curiouser and curiouser!", "Խ��Խ����ˣ�", "Alice's Adventures in Wonderland", "Lewis Carroll", "classic_public_domain"),
    ("impossible", "When you have eliminated the impossible, whatever remains, however improbable, must be the truth.", "�����ų��˲����ܵ������ʣ�µ����۶�ô����˼�飬����Ȼ�����ࡣ", "The Sign of the Four", "Arthur Conan Doyle", "classic_public_domain"),
    ("evidence", "The evidence supports a strong relationship between canopy density and surface temperature.", "֤��֧�ֹڲ��ܶ���ر��¶�֮����ڽ�ǿ��ϵ��", "Editorial scientific example", "Dictionary editorial team", "scientific_example"),
    ("satellite", "The satellite image was corrected before the vegetation index was calculated.", "�ڼ���ֲ��ָ��֮ǰ������Ӱ���Ѿ����У����", "Editorial remote-sensing example", "Dictionary editorial team", "scientific_example"),
    ("pixel", "Each valid pixel contributes one observation to the regional summary.", "ÿ����Ч��Ԫ����Ϊ����ͳ���ṩһ���۲�ֵ��", "Editorial remote-sensing example", "Dictionary editorial team", "scientific_example"),
    ("vegetation", "Healthy vegetation usually reflects more near-infrared radiation than visible red light.", "����ֲ��ͨ������ȿɼ�������Ľ�������䡣", "Editorial remote-sensing example", "Dictionary editorial team", "scientific_example"),
    ("reflectance", "Surface reflectance should be compared only after the bands have been aligned.", "ֻ���ڲ�����ɶ���󣬲��ܱȽϵر������ʡ�", "Editorial remote-sensing example", "Dictionary editorial team", "scientific_example"),
    ("slope", "A steep slope can change the amount of illumination received by a surface.", "���»�ı�ر����յ�����������", "Editorial terrain example", "Dictionary editorial team", "scientific_example"),
    ("evidence", "A single unusual pixel is weak evidence unless nearby observations show the same pattern.", "�����ڽ��۲������ͬģʽ�����򵥸��쳣��Ԫ��֤�����Ⱥ�����", "Editorial scientific example", "Dictionary editorial team", "scientific_example"),
]


def create_database():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=OFF")
    conn.execute("PRAGMA synchronous=OFF")
    conn.execute("PRAGMA temp_store=MEMORY")
    conn.executescript("""
    CREATE TABLE entries (
        id INTEGER PRIMARY KEY,
        word TEXT NOT NULL,
        normalized TEXT NOT NULL,
        direction TEXT NOT NULL,
        traditional TEXT,
        phonetic TEXT,
        phonetic_numeric TEXT,
        coca_rank INTEGER,
        bnc_rank INTEGER,
        collins INTEGER,
        quality_score INTEGER NOT NULL,
        flags_json TEXT NOT NULL,
        tags_json TEXT NOT NULL,
        source TEXT NOT NULL
    );
    CREATE TABLE senses (
        id INTEGER PRIMARY KEY,
        entry_id INTEGER NOT NULL REFERENCES entries(id),
        sense_order INTEGER NOT NULL,
        pos TEXT,
        pos_code TEXT,
        definition TEXT NOT NULL,
        translations_json TEXT NOT NULL,
        domains_json TEXT NOT NULL
    );
    CREATE TABLE forms (
        id INTEGER PRIMARY KEY,
        entry_id INTEGER NOT NULL REFERENCES entries(id),
        relation TEXT NOT NULL,
        form TEXT NOT NULL
    );
    CREATE TABLE examples (
        id INTEGER PRIMARY KEY,
        headword TEXT NOT NULL,
        sentence TEXT NOT NULL,
        translation TEXT NOT NULL,
        source_title TEXT NOT NULL,
        source_author TEXT NOT NULL,
        source_type TEXT NOT NULL
    );
    CREATE INDEX idx_entries_normalized ON entries(normalized);
    CREATE INDEX idx_entries_direction_score ON entries(direction, normalized, quality_score DESC);
    CREATE INDEX idx_senses_entry_order ON senses(entry_id, sense_order);
    CREATE INDEX idx_examples_headword ON examples(headword);
    CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """)
    counters = Counter()
    insert_entry = conn.execute
    def add(entry):
        nonlocal counters
        cur = insert_entry("INSERT INTO entries(word,normalized,direction,traditional,phonetic,phonetic_numeric,coca_rank,bnc_rank,collins,quality_score,flags_json,tags_json,source) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            entry["word"], entry["normalized"], entry["direction"], entry.get("traditional"), entry.get("phonetic"), entry.get("phonetic_numeric"),
            entry.get("coca_rank"), entry.get("bnc_rank"), entry.get("collins"), entry["quality_score"], json.dumps(entry["flags"], ensure_ascii=False), json.dumps(entry["tags"], ensure_ascii=False), entry["source"],
        ))
        entry_id = cur.lastrowid
        for idx, sense in enumerate(entry["senses"]):
            insert_entry("INSERT INTO senses(entry_id,sense_order,pos,pos_code,definition,translations_json,domains_json) VALUES (?,?,?,?,?,?,?)", (entry_id, idx, sense.get("pos"), sense.get("pos_code"), sense["definition"], json.dumps(sense["translations"], ensure_ascii=False), json.dumps(sense["domains"], ensure_ascii=False)))
        for form in entry["forms"]:
            insert_entry("INSERT INTO forms(entry_id,relation,form) VALUES (?,?,?)", (entry_id, form["relation"], form["form"]))
        counters[entry["direction"]] += 1
    for entry in read_mdx_records(MDX_PATH):
        add(parse_mdx_entry(*entry))
        if counters["en-zh"] % 100000 == 0:
            print(f"ECDICT {counters['en-zh']}", flush=True)
    for entry in parse_cedict(CEDICT_PATH):
        add(entry)
    for row in EXAMPLES:
        conn.execute("INSERT INTO examples(headword,sentence,translation,source_title,source_author,source_type) VALUES (?,?,?,?,?,?)", row)
    metadata = {
        "schema_version": "1.0",
        "generated_at": "2026-12-18",
        "source_english": str(MDX_PATH),
        "source_chinese": str(CEDICT_PATH),
        "entry_counts": dict(counters),
        "example_count": len(EXAMPLES),
        "quality_note": "ԭʼ�ʵ�δ���޸ġ���ϴ���ִ��ԡ����塢���򡢴��Ρ���Ƶ�����Ա�ǩ����Դ��",
    }
    for key, value in metadata.items():
        conn.execute("INSERT INTO metadata(key,value) VALUES (?,?)", (key, json.dumps(value, ensure_ascii=False)))
    conn.commit()
    conn.execute("ANALYZE")
    conn.commit()
    conn.close()
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    create_database()

