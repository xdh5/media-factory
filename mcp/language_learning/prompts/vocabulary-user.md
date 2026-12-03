# 编写多语言词表

根据本次英文主题 `topic` 和目标语言列表 `target_languages`，为每种语言编写同一组十个概念的词表。使用去重查询返回的 `recent_words`、`minimum_new_words` 和 `word_history_days` 判断新词比例。

## 教学与选词

- 目标中文 `zh` 使用英文教学；其他目标语言一律使用中文教学。目标语言使用本次传入的小写 ISO 代码。
- 主题必须为一个不含空格的英文单词，与 `topic` 完全一致，避开所选语言已入库主题和本批主题。
- 十个概念与主题直接相关、互不重复，优先选 A1～A2 的日常高频词。至少 `minimum_new_words` 个英语概念不在 `recent_words` 中。
- 每种语言必须包含同一组十个概念，英语概念和中文释义按同样顺序排列，不得缺少或多出语言。
- 外语教学画面与配音只使用中文释义和目标词。
- 中文目标词与中文释义一致，读音用带声调拼音；韩语按韩文音节用半角连字符分隔罗马音；其他语言使用合适的音标或转写，不得留下空读音。
- 同时核对词义、拼写和读音。程序校验结构与顺序，词义准确性由宿主负责。

## 字段含义

| 字段 | 内容 |
| --- | --- |
| `english` | 英语概念，用于去重和图片对应 |
| `chinese` | 中文释义 |
| `target` | 目标语言的词语 |
| `pronunciation` | 目标词的读音 |

## 输出格式

只输出 JSON，不加说明或代码围栏。顶层为 `_topic_english` 和 `languages`，其中 `languages` 的键必须与本次 `target_languages` 完全一致，每种语言恰好十个词条。

每个词条必须包含四个非空字符串字段：`english`、`chinese`、`target`、`pronunciation`。将完整 JSON 文本作为 `response_text`，与 `topic`、`target_languages` 一起交给 `validate_pack_words`。
