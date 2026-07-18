# adapter: video

> **接口契约 stub（spec §8.1 非目标）**。视频摄入属 §2.2 明确非目标——**仅维护接口契约、不实现**，除非出现视频来源需求**且**用户显式批准（spec §2.3 越界守则）。
>
> 接缝存在 ≠ 现在就插。本文件仅钉死未来接入时的端口契约，编译器 / lint / 索引 / Obsidian 届时一行不改（hexagonal architecture，spec §1.2）。

## 输入（未来）

- 视频文件 / URL。
- 推荐转录：Whisper / funasr ASR（spec §8.1）。

## 输出（未来）

`raw/video/<id>.md` = 字幕 + 时间戳 + 元数据：

```text
---
id: <slug>
type: source                        # 视频来源默认产 source 卡（与 web/paper 一致）
title: <视频标题>
sources: [raw/video/<id>.md]
# ... 通用 10 字段
---

# <标题>

## 字幕
[00:00:12] ...
[00:00:45] ...

## 元数据
- 时长: ...
- 来源: <url>
```

## 占位默认（接入时定，现仅占位）

| 项 | 默认规则（占位） |
|----|------------------|
| 标题来源 | 视频标题 / 首句字幕 |
| 摘要长度 | ≤200 字 |
| tag 数量 | 3–8 个 |
| frontmatter 必填 | SCHEMA §5 通用 10 字段 + `sources`（source 型） |

## 触发条件（spec §2.2）

出现视频来源需求 + 用户显式批准 → 方可充实本契约并实现 adapter。在此之前保持 stub。
