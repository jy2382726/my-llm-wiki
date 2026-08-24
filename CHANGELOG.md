# Changelog

本文件记录 my-llm-wiki 的显著变更。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)；
版本发布流程（tag / Release）见 [docs/guides/upgrade.md](docs/guides/upgrade.md)。

## [Unreleased]

### 新增
- `install.py`：一键安装 + 自检（建 `.venv`、装 dev 依赖、生成 `.env` 骨架、环境就绪报告；
  `--check` 只体检零副作用）。
- bootstrap 建库自动种 `.obsidian/` 四件套（假 tag 压制 CSS + 启用清单 + 图谱隐 raw +
  Dataview 启用预置）；vault `.gitignore` 白名单补 `appearance.json` / `community-plugins.json`
  （Obsidian 设置随 vault git 分发，修换机器丢启用状态的缺口）。
- 公开分发件：README 重写、升级与版本对齐指南（`docs/guides/upgrade.md`）、MIT LICENSE。

### 变更
- README 重写（旧版为 Phase V 解耦前描述，已过时）。
