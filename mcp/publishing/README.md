# 📤 通用发布

从选成片到发布完成，一套工具处理账号检查、素材准备和发布记录。

| 工具 | 用来干什么 |
| --- | --- |
| `publishing_list_account_groups` | 看有哪些账号可以用 |
| `publishing_list_outputs` | 找已经做好的成片 |
| `publishing_list_publications` | 查以前发过什么、预约了什么 |
| `publishing_preview` | 看这次发什么、发给谁、什么时候发，标出重复内容 |
| `publishing_prepare_publications` | 跳过已发内容，检查全部账号，自动准备素材和发布清单 |
| `publishing_start_batch` | 开始发布或预约，每条成功后自动保存记录 |
| `publishing_batch_status` | 看任务进度、成功、跳过、记录保存情况和失败原因 |

先找成片和账号，需要核对时预览，再准备并开始发布。准备时自动下载缺失素材；平台需要公开链接时自动上传本地视频。全部目标账号通过检查后才传输素材和发布。

发布时间、文案、配图和平台选项由对应 Skill 确定。账号需要登录时使用 Publisher 的登录工具扫码或授权。部分发布失败也会保存已成功的记录。

根目录 `.env` 配置数据库和素材存储。

```sh
python -m media_factory_mcp.publishing
```
