# Factory 小红书本机任务服务


安装或更新到脚本 1.8.0 以上，并允许 Tampermonkey 连接 `127.0.0.1`。Factory 通过系统默认浏览器打开官方发布页，不控制浏览器，上传、填写、话题选择、官方预约和发布仍由同一个油猴脚本执行，不使用账号组。

油猴直接读取 Factory 发送的 JSON，无需操作面板。手动粘贴视频 URL 数组需使用 1.7.0 或以上版本，格式参考[油猴使用说明](../../integrations/media-publisher/docs/xiaohongshu-userscript.md)。直接使用 CLI 时准备 UTF-8 JSON 清单。

```json
{
  "jobs": [
    {
      "id": "video-001",
      "video_path": "C:/Videos/视频.mp4",
      "title": "视频标题",
      "hashtags": "#旅行 #生活",
      "schedule_at": ""
    }
  ]
}
```

每条 `id` 唯一，`video_path` 指向本机视频。`schedule_at` 留空立即发布，官方预约填北京时间 `YYYY-MM-DDTHH:mm`。省略 `hashtags` 时选择 4 个不同的网页推荐话题，不足时停止。指定话题可用字符串或字符串数组，空数组或空字符串表示不加话题。`id` 仅用于本机任务跟踪。网页只填写视频、标题、话题和可选预约时间，其他选项保持默认值。

在 Factory 根目录使用项目 Python 环境运行以下命令。

```powershell
python -m tools.publishing.xiaohongshu_bridge serve --manifest "发布任务.json"
```

运行 `serve` 即授权整批自动发布。清单通过校验且端口绑定成功后，Factory 请求系统打开官方发布页。已有发布页时可加 `--no-open`。保持目标账号的[发布页](https://creator.xiaohongshu.com/publish/publish?source=official)可见，不要同时打开不同账号的发布页。脚本每四秒尝试连接 `127.0.0.1:43871`，领取成功后自动上传并提交，无需粘贴地址或点击开始。输入框有内容或正在编辑时不会接单。多窗口只有第一个领取的页面执行，不按账号筛选。五分钟无人领取则关闭服务，批次结束或失败后自动关闭。运行期间保持页面和 CLI 打开。

首次连接信任当前本机服务，配对密钥保存在用户目录 `.media-publisher/xiaohongshu.key` 和油猴脚本存储中，以后校验服务签名。首次使用请确保端口由自己的 Factory 任务服务 占用。首次领取后只接受已配对的脚本。需要重新配对时先关闭本机服务，清除该脚本的油猴存储，并删除用户目录下的 `.media-publisher/xiaohongshu.paired`，下次运行时自动配对。服务只提供清单内的视频，不读取浏览器 Cookie。状态文件仅记录任务进展，不含连接令牌。

读取执行状态：

```powershell
python -m tools.publishing.xiaohongshu_bridge status --state "本次执行状态文件.json"
```

该命令隐藏连接令牌。`queued` 表示未执行，`running` 表示已开始，`submitting` 表示已保存提交意图，`submitted` 表示已点击提交，`observed_success` 表示脚本观察到平台成功提示，`blocked` 表示提交前停止，`uncertain` 表示提交后结果不明。Factory 发布计划结束后自动将成功项以 `userscript_observed` 写入 D1，账号和作品链接留空。状态中的 `receipt_ids` 列出写入的记录，有 `receipt_error` 时使用 `publishing_xiaohongshu_sync` 补写。核实后的作品回执优先。独立 CLI 清单没有发布计划，不自动登记。

执行事件逐条写入本地状态文件。脚本重载、页面整页刷新或服务退出后不自动恢复提交。领取冲突、执行中或不明状态会阻止再次领取，避免重复发布。先核实平台结果，再为剩余任务生成新清单和新会话；原状态文件保留。结束后使用 `Ctrl+C` 关闭服务。

队列结束后也可以执行 `python -m tools.publishing.xiaohongshu_bridge stop --state "本次执行状态文件.json"` 关闭后台服务。服务关闭时保存关闭时间，已提交的预约仍由平台执行。
