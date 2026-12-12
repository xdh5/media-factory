# 小红书发布韩语成片

本流程只在用户指定小红书时执行。使用本机浏览器当前登录账号，不创建账号组，不把小红书提交到尚不支持它的发布 MCP。宿主按可用的浏览器操作技能使用真实官方页面，内容判断和标题精简由宿主完成。

## 查询 Cloudflare 成片

在 Factory 根目录使用项目 Python 环境运行：

```powershell
.venv/Scripts/python.exe -m workflows.language_learning.publishing_xiaohongshu preview --publish-date 2026-12-15
```

示例日期须替换为用户指定日期。默认查询 `language_learning` 业务的 `en-ko` 原版和 `en-ko-quiz` 问答版，单独指定版本时传 `--versions standard` 或 `--versions quiz`。原版旧分段沿用现有完整性筛选，来源别名合并后分别查重。不得把中文成片或缺失版本当成韩语成片。

`preview` 只查询 D1，不下载、不上传、不发布。未提供真实账号时，`deduplication_complete` 为假，只能用于浏览内容；`existing` 为空不能解释为该账号没有发过。`missing_versions` 非空时报告缺少的版本，不自动补生产。

工具返回成片标题、定稿标签、R2 恢复清单、版本和分片信息。标题超过平台二十字符限制时由宿主根据原意精简，不截断生造。保留定稿 hashtag，不编造话题。

## 真实账号与全部平台预检

1. 打开当前本机浏览器的[小红书官方发布页](https://creator.xiaohongshu.com/publish/publish?source=official)，检查实际上传入口、可用发布表单和账号身份。确认用户当前登录账号的真实账号 ID 和昵称，不能用账号组名称、Cookie 或过期时间代替。
2. 登录或验证码需求立即通知用户，展示页面中的二维码或官方授权入口；页面、网络检测失败单独报告。无法确认真实账号 ID 时停止，不用昵称伪造 ID。
3. 如果本次还发其他平台，先完成所有目标账号的真实预检，任何一个不通过都不恢复视频、不上传、不发布。
4. 取得真实账号 ID 后，增加 `--account-id` 再运行预览，按作品标识及来源别名、真实账号、平台和分片查重。只处理 `pending`，原版与问答版互不替代；已发或已预约的条目跳过。
5. 全部预检通过后先提示 **全部账号已登录，开始发布**，再准备素材，无须再次确认。

## 从 R2 恢复并发布

```powershell
.venv/Scripts/python.exe -m workflows.language_learning.publishing_xiaohongshu prepare --publish-date 2026-12-15 --account-id "真实小红书账号ID"
```

`prepare` 复用既有 R2 下载接口，只恢复待发成片，已有本地成片可以复用，返回 `video_path` 和 `plan_path`。该命令不自行核实登录，宿主必须先完成上述预检。依赖或凭据缺失时报告实际缺项，不把成功安装依赖说成当前聊天已经接入 MCP。

不传时间参数时，沿用技能的计划日期北京时间16:00规则，已过则立即发布。用户明确要求立即发布时加 `--publish-at immediate`；指定预约时间时传带时区时间，例如 `--publish-at "2026-12-15T18:00:00+08:00"`。命令只准备预约参数，不是本地计时器。

每条使用准备清单中的本地视频、标题、hashtag 和可选预约时间，在当前账号的官方页面执行。上传后选择平台同名话题，检查真实话题节点；预约时检查定时开关和实际时间，设置失败不得回退立即发布。按现有技能要求如实完成平台 AI 内容声明。

已有油猴脚本可以在普通视频任务中帮助填写和提交，参见[脚本说明](../../../../integrations/media-publisher/docs/xiaohongshu-userscript.md)。它目前没有 CLI 接收任务入口、清单导入和自动保存 D1 回执能力，也不自动操作 AI 声明。需要声明时由宿主直接操作官方发布表单，完成声明后再提交，不能把准备清单生成当成发布完成。

按顺序逐条执行。操作间随机停顿2～5秒，视频间休息60～120秒，每提交5条再休息5分钟；平台加载等待另外计算。遇登录、验证码、平台限制或结果不明时立即提醒并停止队列，不连续重试。休息不改变官方预约时间。

## 核实并保存回执

每条提交后到官方内容管理核对真实账号、实际标题、原版或问答版、对应视频、作品 ID 或链接及状态。预约还需核对平台保存的准确时间，不能仅凭发布按钮已点击或本地队列状态记为成功。成功项逐条登记，失败或不明项不登记、不重发。

将实际核实结果保存为本地 UTF-8 JSON 数组，字段为：

- `publication_id`、`content_part`：对应准备清单的 `record`，不得自行生成新标识。
- `account_id`：与准备清单一致的真实账号 ID。
- `title`：实际提交并在平台核实的标题。
- `status`：平台确认已发布使用 `published`，已预约使用 `scheduled`。
- `publish_at`：带时区的完整时间，立即发布使用实际成功时间，预约使用平台保存的预约时间。
- `external_id`、`external_url`：真实作品 ID 或作品链接，至少有一项，不能填发布页地址。

```powershell
.venv/Scripts/python.exe -m workflows.language_learning.publishing_xiaohongshu record --plan "准备结果中的plan_path" --results "已核实结果.json"
```

登记命令使用现有 D1 回执接口，按小红书平台和当前真实账号保存，不运行发布。写入失败时保留本地核实结果并重试登记，不重新上传作品。最终按账号、原版或问答版、分片报告发布、预约、跳过、失败和回执保存情况。
