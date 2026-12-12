# 小红书发布韩语成片

本流程只在用户指定小红书时执行。使用本机浏览器当前登录账号，由 Publisher 的 `xiaohongshu-publish.user.js` 油猴脚本执行上传和发布，CLI 只负责清单、本机视频传输和状态保存。宿主负责账号预检、启动连接、读取执行状态及平台结果核实，内容判断和标题精简由宿主完成。不创建账号组，不把小红书提交到尚不支持它的发布 MCP。

## 查询 Cloudflare 成片

在 Factory 根目录使用项目 Python 环境运行：

```powershell
.venv/Scripts/python.exe -m workflows.language_learning.publishing_xiaohongshu preview --publish-date 2026-12-15
```

示例日期须替换为用户指定日期。默认查询 `language_learning` 业务的 `en-ko` 原版和 `en-ko-quiz` 问答版，单独指定版本时传 `--versions standard` 或 `--versions quiz`。原版旧分段沿用现有完整性筛选，来源别名合并后分别查重。不得把中文成片或缺失版本当成韩语成片。

`preview` 只查询 D1，不下载、不上传、不发布。未提供真实账号时，`deduplication_complete` 为假，只能用于浏览内容；`existing` 为空不能解释为该账号没有发过。`missing_versions` 非空时报告缺少的版本，不自动补生产。

工具返回成片标题、定稿标签、R2 恢复清单、版本和分片信息。标题超过平台二十字符限制时由宿主根据原意精简，不截断生造。保留定稿 hashtag，不编造话题。

## 真实账号与全部平台预检

1. 打开当前本机浏览器的[小红书官方发布页](https://creator.xiaohongshu.com/publish/publish?source=official)，检查实际上传入口、可用发布表单和账号身份。确认用户当前登录账号的真实账号 ID 和昵称，不能用账号组名称、Cookie 或过期时间代替。检查已安装 Tampermonkey 和最新版 Publisher 脚本，面板应有「连接本机 CLI 任务」入口；缺失时展示[安装入口](https://raw.githubusercontent.com/xdh5/media-publisher/main/userscripts/xiaohongshu-publish.user.js)，等用户安装或更新并刷新后继续，不能悄悄改用宿主直接提交。
2. 登录或验证码需求立即通知用户，展示页面中的二维码或官方授权入口；页面、网络检测失败单独报告。无法确认真实账号 ID 时停止，不用昵称伪造 ID。
3. 如果本次还发其他平台，先完成所有目标账号的真实预检，任何一个不通过都不恢复视频、不上传、不发布。
4. 取得真实账号 ID 后，增加 `--account-id` 再运行预览，按作品标识及来源别名、真实账号、平台和分片查重。只处理 `pending`，原版与问答版互不替代；已发或已预约的条目跳过。
5. 全部预检通过后先提示 **全部账号已登录，开始发布**，再准备素材，无须再次确认。

## 从 R2 恢复并发布

```powershell
.venv/Scripts/python.exe -m workflows.language_learning.publishing_xiaohongshu prepare --publish-date 2026-12-15 --account-id "真实小红书账号ID"
```

`prepare` 复用既有 R2 下载接口，只恢复待发成片，已有本地成片可以复用，返回 `video_path`、`plan_path` 和 `publisher_manifest_path`。Publisher 清单只包含通用任务 ID、视频路径、标题、hashtag、预约时间和内部 AI 声明标记，不含韩语业务规则或账号组。该命令不自行核实登录，宿主必须先完成上述预检。依赖或凭据缺失时报告实际缺项，不把成功安装依赖说成当前聊天已经接入 MCP。

不传时间参数时，沿用技能的计划日期北京时间16:00规则，已过则立即发布。用户明确要求立即发布时加 `--publish-at immediate`；指定预约时间时传带时区时间，例如 `--publish-at "2026-12-15T18:00:00+08:00"`。命令只准备预约参数，不是本地计时器。

检查清单标题不超过二十字符，需要精简时同步更新准备清单和 Publisher 清单中的标题。确认没有缺失版本或不完整分片后启动：

```powershell
.venv/Scripts/python.exe -m workflows.language_learning.publishing_xiaohongshu serve --plan "准备结果中的plan_path"
```

该命令运行 Publisher 的本机任务服务，只监听 `127.0.0.1`。保持服务运行，从输出的 `state_path` 文件读取本次 `connect_url`，不要把含令牌的地址写入聊天或外部文档。在油猴面板「连接本机 CLI 任务」中填写该地址并连接，核对自动载入的视频、标题、hashtag 和预约时间，再点击油猴面板的「开始自动发布」。预检已经通过且用户已授权发布时，无须再次询问是否开始。

实际上传、同名话题选择、AI 内容声明、官方预约、停顿和提交全部由 Publisher 油猴脚本执行。韩语任务带有 `ai_generated` 内部标记，脚本选择并核实平台「笔记含AI合成内容」声明，设置失败停止。宿主不绕过脚本操作网页发布按钮。参见[脚本说明](../../../../integrations/media-publisher/docs/xiaohongshu-userscript.md)。

油猴只从本机服务领取本次清单的视频。每个会话只允许一个脚本执行端领取；提交前先保存 `submitting`，平台显示成功后保存 `observed_success`。`submitting`、`submitted` 或 `uncertain` 都不是已核实成功，不能据此直接重发或登记 D1。

读取本地执行状态：

```powershell
.venv/Scripts/python.exe integrations/media-publisher/userscripts/xiaohongshu_bridge.py status --state "本次state_path"
```

状态输出不包含连接令牌。按有意义的状态变化跟进，任务完成或需要用户处理时及时报告。CLI 只保存脚本观察，不自动确认平台作品。浏览器整页刷新、脚本重载或服务退出后停止本次自动执行，先核实已提交任务再准备剩余清单，不自动重新领取结果不明项。发布结束后关闭本机服务，保留状态文件供核实。

按顺序逐条执行。操作间随机停顿2～5秒，视频间休息60～120秒，每提交5条再休息5分钟；平台加载等待另外计算。遇登录、验证码、平台限制或结果不明时立即提醒并停止队列，不连续重试。休息不改变官方预约时间。

## 核实并保存回执

读取脚本结果后，到官方内容管理只读核对真实账号、实际标题、原版或问答版、对应视频、作品 ID 或链接及状态。预约还需核对平台保存的准确时间，不能仅凭发布按钮已点击或本地队列状态记为成功。成功项逐条登记，失败或不明项不登记、不重发。Publisher 任务 ID 为准备记录的 `publication_id` 加 `:part` 和分片号，可用它对应脚本事件与 Factory 记录。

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
