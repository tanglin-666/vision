# ��ϴ��ʵ�ṹ

�����ļ�Ϊ `data/dictionary.db`��ʹ�� SQLite�����ݿⱣ��ԭʼ�����Ŀ�׷����Դ��ͬʱ��չʾ�������Ϣ�𿪱��档

## ��Ҫ��

### `entries`

һ�д���һ���ʵ������Ӣ�������� `direction` Ϊ `en-zh`����Ӣ����Ϊ `zh-en`��

| �ֶ� | ���� |
|---|---|
| `id` | ������� |
| `word` | ԭʼ��ͷ |
| `normalized` | ���ڲ�ѯ�� Unicode NFKC �Ӵ�Сд��һ��ֵ |
| `direction` | ��ѯ���� |
| `traditional` | CC-CEDICT �ķ���д�� |
| `phonetic` | չʾ������������ƴ�� |
| `phonetic_numeric` | CC-CEDICT ԭʼ��������ƴ�� |
| `coca_rank`��`bnc_rank` | ECDICT �е����Ͽ����� |
| `collins` | ����˹�Ǽ� |
| `quality_score` | ����Ĭ��������������� |
| `flags_json` | `network`��`proper_noun`��`informal` ��������ʹ�ñ�� |
| `tags_json` | רҵ���򡢿��Եȼ������ʡ������ֵȱ�ǩ |
| `source` | ԭʼ�ʵ�Ͱ汾 |

### `senses`

һ�д���һ�����塣���ԡ����塢�����ǩ�Ѿ���ԭʼ HTML �ı��в����

| �ֶ� | ���� |
|---|---|
| `entry_id` | �������� |
| `sense_order` | ԭ�ʵ��е�˳�� |
| `pos`��`pos_code` | ���Ĵ������ƺͱ�׼���� |
| `definition` | ���������ĵ��������� |
| `translations_json` | ȥ�غ�˳�����еķ����б� |
| `domains_json` | �������ҽѧ�����ɡ�����������ǩ |

### `forms`

������ι�ϵ������ `run` �Ĺ�ȥʽ����ȥ�ִʺ����ڷִʣ��� `running` ָ��ԭ�� `run`��

### `examples`

�����������Դ�ֶΡ�

| �ֶ� | ���� |
|---|---|
| `headword` | ������ͷ |
| `sentence` | Ӣ������ |
| `translation` | �������ķ��� |
| `source_title` | ��Ʒ���ݽ���༭ʾ������ |
| `source_author` | ���߻�༭��Դ |
| `source_type` | ������ѧ�������ݽ�����ѧʾ��������ʾ���� |

�����У�������Ʒ���ݽ�ֻ�����̵ܶĴ�����Ƭ�Ρ���ѧ��ң�кͼ��������ɱ���Ŀ��д������չʾרҵ�ﾳ�������û�к�������ľ���ð���ڿ�ԭ�ġ�

## ��ѯģ��

`dictionary_service.py` �ṩ `DictionaryService`��

```python
from dictionary_service import DictionaryService

service = DictionaryService()
result = service.search("forest", limit=5)
service.close()
```

һ�����ض������ `primary_senses`��`supplementary_senses`��`forms`��`examples`��`tags` �� `flags`���������Ĭ����ʾ�����壬��רҵ���塢������塢����˵������Դ��Ϣ�Ž��۵�����

## ����ԭ��

1. ԭʼ MDX �� CC-CEDICT �ļ�û�б��޸ġ�
2. ����ȥ�أ�����ԭ�ʵ�˳��
3. רҵ�������ͨ�����г����
4. ���ԡ����ꡢ��Ƶ�����Եȼ������ι�ϵ�ֱ𱣴档
5. ���ô�������ʾ���������塢�����������͵ͽṹ����Ŀ��Ȼ������
6. û�пɿ���Դ��������Ϊ�༭ʾ������αװ����ѧ��Ʒ���ѧ����ԭ�ġ�

