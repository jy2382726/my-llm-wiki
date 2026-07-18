# curate：库运维族（cwd=repo 根）

- **手工卡入册**：`compile.py --sync <vault>`（新 wiki 卡注册进 manifest，origin=manual）。
- **归档**（raw 全源失联的单源卡）：`compile.py --archive <vault>`（dry-run）/ `--archive --apply <vault>`。
- **恢复**：`compile.py --restore <slug> <vault>`。
- **改名**：`compile.py --rename <old> <new> <vault>`（迁移 manifest + 全库替换双链 + 旧 slug 入 aliases）。
- **崩溃恢复**：`compile.py --recover <vault>`（收敛 manifest 到与磁盘一致态 + 清 staging/journal）。
- **协议迁移**：`compile.py --migrate-protocol-version <vault>`（给缺 protocol_version 的条目补当前）。

均不走 staging/journal（运维向，直接操作文件系统 + manifest）。
