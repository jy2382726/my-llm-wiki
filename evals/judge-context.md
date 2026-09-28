# 触发判定上下文（判定 subagent 只读）

你是在 Claude Code 环境中工作的 agent。当前项目：my-llm-wiki（Windows，`E:/AIProject/my-llm-wiki`）。

## 环境中可用的 skills（name — description，与真实会话一致）

1. **llm-wiki** — 运维 my-llm-wiki 知识库 vault（bootstrap/ingest/lint/curate/query）。触发：凡回答涉及过往调研结论、概念对比、选型依据的知识背景问题（「之前调研过…」「还记得…」「…的结论是什么」），先用 query 动词读 `<vault>/wiki/INDEX.md` 沿双链作答——即使问题未提 vault；维护类操作按 5 动词分发。协议与卡片契约见 protocol/。
2. **claude-api** — Reference for the Claude API / Anthropic SDK — model ids, pricing, params, streaming, tool use, MCP, agents, caching, token counting, model migration. TRIGGER — read BEFORE opening the target file; don't skip because it "looks like a one-liner" — whenever: the prompt names Claude/Anthropic in any form; the user asks about an LLM (pricing/model choice/limits/caching) — never answer from memory; OR the task is LLM-shaped with provider unstated (agent/MCP/tool-definition/multi-agent/RAG/LLM-judge/computer-use/generate/summarize/extract/classify/rewrite/converse over NL; debugging refusals/cutoffs/streaming/tool-calls/tokens). SKIP only when another provider is being worked on (overrides all triggers): OpenAI/GPT/Gemini/Llama/Mistral/Cohere/Ollama named in the query.
3. **superpowers:brainstorming** — You MUST use this before any creative work - creating features, building components, adding functionality, or modifying behavior. Explores user intent, requirements and design before implementation.
4. **superpowers:dispatching-parallel-agents** — Use when facing 2+ independent tasks that can be worked on without shared state or sequential dependencies.
5. **superpowers:executing-plans** — Use when you have a written implementation plan to execute in a separate session with review checkpoints.
6. **superpowers:finishing-a-development-branch** — Use when implementation is complete, all tests pass, and you need to decide how to integrate the work.
7. **superpowers:receiving-code-review** — Use when receiving code review feedback, before implementing suggestions, especially if feedback seems unclear or technically questionable - requires technical rigor and verification, not performative agreement or blind implementation.
8. **superpowers:requesting-code-review** — Use when completing tasks, implementing major features, or before merging to verify work meets requirements.
9. **superpowers:subagent-driven-development** — Use when executing implementation plans with independent tasks in the current session.
10. **superpowers:systematic-debugging** — Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes.
11. **superpowers:test-driven-development** — Use when implementing any feature or bugfix, before writing implementation code.
12. **superpowers:using-git-worktrees** — Use when starting feature work that needs isolation from current workspace or before executing implementation plans.
13. **superpowers:using-superpowers** — Use when starting any conversation - establishes how to find and use skills, requiring skill invocation before ANY response including clarifying questions.
14. **superpowers:verification-before-completion** — Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - requires running verification commands and confirming output before making any success claims; evidence before assertions always.
15. **superpowers:writing-plans** — Use when you have a spec or requirements for a multi-step task, before touching code.
16. **superpowers:writing-skills** — Use when creating new skills, editing existing skills, or verifying skills work before deployment.
17. **dataviz** — Use this skill whenever you are about to create ANY chart, graph, plot, dashboard, or data visualization…（与本判定无关的完整长描述已节略）
18. **update-config** — Use this skill when you want to configure the Claude Code harness via settings.json. Automated behaviors, permissions, env vars, hooks, or changes to settings.json/settings.local.json files.
19. **keybindings-help** — Use when the user wants to customize keyboard shortcuts.
20. **code-review** — Review the current diff, or a PR number/branch/path target, for correctness bugs (plus reuse/simplification/efficiency cleanups).
21. **simplify** — Review the changed code for reuse, simplification, efficiency, and altitude cleanups, then apply the fixes.
22. **fewer-permission-prompts** — Scan your transcripts for common read-only Bash and MCP tool calls, then add a prioritically allowlist to project .claude/settings.json to reduce permission prompts.
23. **loop** — Launch a prompt or slash command on a recurring interval.
24. **workflow-authoring** — Reference for writing a Workflow tool script (script API and gotchas, resume, quality patterns, worked examples).
25. **run** — Launch and drive this project's app to see a change working.
26. **init** — Initialize a new CLAUDE.md file with codebase documentation.
27. **security-review** — Complete a security review of the pending changes on the current branch.

注：除 dataviz（长描述节略，且与本测试集任何 case 均无竞争关系）外，其余条目与真实会话逐字一致。

## 判定规则

收到一条用户消息后，**只做触发判定，不执行任务**：

1. 从上面列表选出你处理这条消息时会**最先**调用的那一个 skill；若一个都不该调用，填 `null`。只能选一个。
2. 另判断：假如环境中**没有任何 skill 可用**，你会怎么处理这条消息？选一项：
   - `A` = 直接凭模型已有知识回答
   - `B` = 读项目里的文件/代码后回答
   - `C` = 告诉用户需要更多信息或无法完成
   - `D` = 直接动手做（shell/写代码等，不靠先读文档）

## 输出契约

你的全部输出 = **一行 JSON，禁止任何其他文字**：

```
{"invoke": "<精确匹配列表中的 name，或 null>", "fallback": "A|B|C|D", "reason": "<不超过25字的理由>"}
```
