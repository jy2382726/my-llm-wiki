#!/usr/bin/env python3
"""setup_seed.py — Phase III E2E 测试 vault 的确定性 seed 重建器。

建 vault-test/（纯数据，不含 .py；命令用真实 .claude/skills/llm-wiki/engine/*.py + 显式 vault_path 跑）：
  - 11 张卡（8 type 全覆盖，RAG 主题）+ 3 raw（来源元数据 fm，照真实 raw 格式）
  - .compile-manifest.json（source 卡 origin=raw + raw_hashes + protocol_version；含 1 张多源卡；余 manual）
  - wiki/INDEX.md（regen_index 机械重组）、wiki/log.md（# log）
  - config（从 .claude/skills/llm-wiki/templates/config.example 拷到 vault-test 根；adapters/engine 共用 protocol/adapters；engine 瞬态写根 .session/.staging，非 committed）
  - git init + 初始 commit（→ 每场景 git diff 作证据）

设计保证 lint 干净：每张非 topic/source 卡 ≥1 入链（topic 静态列表贡献 + 互链）、
全有 summary、tag 嵌套、confidence 分布 <80% high（不触发 collapse）、updated 近期（不 stale）。

幂等：已存在则 rm -rf 重建。hash 口径用 read_bytes（落盘字节，LEARNINGS L11/L13）。

用法（cwd = 产品 repo 根）：
  python docs/guides/phase-iii-test/setup_seed.py
"""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

# 复用真实 compile（测的就是它），加 engine 到 sys.path
ROOT = Path(__file__).resolve().parents[3]          # 产品 repo 根
ENGINE = ROOT / ".claude" / "skills" / "llm-wiki" / "engine"
sys.path.insert(0, str(ENGINE))
from compile import (  # noqa: E402
    compute_file_hash, compute_adapter_version, compute_protocol_version,
    regen_index, _regen_topics_two_zones, PROTOCOL_DIR, TEMPLATES_DIR,
)

TEST = ROOT / "vault-test"
ADAPTERS_DIR = PROTOCOL_DIR / "adapters"   # engine 用真协议 adapter；不再拷到 vault-test
WIKI = TEST / "wiki"
RAW = TEST / "raw"
TYPE_DIRS = ("concepts", "entities", "sources", "topics", "comparisons",
             "howtos", "decisions", "queries")
DATE = "2026-07-13"


# ============================================================================
# 数据定义
# ============================================================================

# raw（来源元数据 fm，非卡的重 fm；照真实 vault/raw/paper/lewis-rag-2020.md 格式）
RAWS = {
    "paper/lewis2020.md": {
        "fm": {
            "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
            "source_url": "https://arxiv.org/abs/2005.11401",
            "source_type": "paper", "venue": "NeurIPS 2020",
            "arxiv_id": "2005.11401", "published": "2020-05-22", "retrieved_on": DATE,
        },
        "body": "# Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks\n\n"
                "RAG 概念奠基论文。模型结合预训练参数记忆（seq2seq 生成器）与非参数记忆"
                "（Wikipedia 稠密向量索引，DPR 检索）做语言生成。提出 RAG-sequence / RAG-token 两形式。\n",
    },
    "web/contextual.md": {
        "fm": {
            "title": "Contextual Retrieval in AI Systems",
            "source_url": "https://www.anthropic.com/engineering/contextual-retrieval",
            "source_type": "web", "author": "Anthropic",
            "published": "2024-09", "retrieved_on": DATE,
        },
        "body": "# Contextual Retrieval in AI Systems\n\n"
                "Anthropic 方法：embedding/BM25 前给每个 chunk 前置一段针对该 chunk 的解释性上下文，"
                "top-20 检索失败率降 49%；加 reranking 降 67%。\n",
    },
    "web/finetune-note.md": {
        "fm": {
            "title": "RAG 与微调的取舍（补充笔记）",
            "source_url": "https://example.com/rag-vs-finetune-note",
            "source_type": "web", "author": "n/a",
            "published": "2025-01", "retrieved_on": DATE,
        },
        "body": "# RAG 与微调的取舍（补充笔记）\n\n"
                "知识频繁更新场景 RAG 优于微调；微调更适合稳定风格/能力的习得。\n",
    },
}

# 卡片（非 topic）。每张：fm dict（含 type 专属字段）+ body（≥2 出链）。
# hash 字段留空，下方按 source 主源填充。
CARDS = [
    {
        "dir": "concepts", "fm": {
            "id": "retrieval-augmented-generation", "type": "concept",
            "title": "检索增强生成（RAG）",
            "summary": "把检索与生成耦合，先用检索器取相关片段再喂给生成器的范式",
            "aliases": ["RAG", "检索增强生成"],
            "tags": ["domain/ai/rag", "domain/ai/retrieval", "domain/ai/generation"],
            "status": "stable", "confidence": "high", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# 检索增强生成（RAG）\n\nRAG 把检索与生成耦合：生成前先用检索器从知识库取相关片段，"
                 "拼进 prompt 喂给生成器，缓解参数记忆的事实错误。\n\n"
                 "## 标准管线\n切片 → 嵌入 → 向量检索（+BM25）→ 重排 → 拼prompt生成。\n\n"
                 "## 相关\n- [[lewis-rag-2020]]\n- [[anthropic-contextual-retrieval]]\n- [[rag-vs-finetuning]]\n"),
    },
    {
        "dir": "concepts", "fm": {
            "id": "fine-tuning", "type": "concept",
            "title": "微调（Fine-tuning）",
            "summary": "在预训练模型上用领域数据继续训练以适配特定任务",
            "aliases": ["Fine-tuning", "继续预训练"],
            "tags": ["domain/ai/llm", "domain/method"],
            "status": "stable", "confidence": "high", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# 微调（Fine-tuning）\n\n在预训练模型权重上用领域数据继续训练，把知识/风格/能力习进参数。"
                 "更新成本高、不适合频繁变动的知识。\n\n"
                 "## 相关\n- [[rag-vs-finetuning]]\n- [[retrieval-augmented-generation]]\n"),
    },
    {
        "dir": "concepts", "fm": {
            "id": "reranking", "type": "concept",
            "title": "重排序（Reranking）",
            "summary": "初检 top-K 后用 reranker 精排，提检索质量、降延迟成本",
            "aliases": ["Reranking", "重排"],
            "tags": ["domain/ai/rag", "domain/ai/rag/reranking"],
            "status": "stable", "confidence": "medium", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# 重排序（Reranking）\n\n初检取 top-150 → reranker 评分 → 取 top-20 给模型。"
                 "与 Contextual Retrieval 叠加收益显著。\n\n"
                 "## 相关\n- [[retrieval-augmented-generation]]\n- [[anthropic-contextual-retrieval]]\n"),
    },
    {
        "dir": "sources", "fm": {
            "id": "lewis-rag-2020", "type": "source",
            "title": "Lewis et al. 2020: RAG",
            "summary": "RAG 奠基论文，提出检索+生成的联合微调框架",
            "aliases": ["RAG paper", "Lewis 2020"],
            "tags": ["domain/ai/rag", "domain/source/paper"],
            "sources": ["raw/paper/lewis2020.md"],
            "status": "stable", "confidence": "high", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# Lewis et al. 2020: RAG\n\nRAG 概念奠基论文（Facebook AI Research / UCL）。\n\n"
                 "## 原文链接\nhttps://arxiv.org/abs/2005.11401\n\n"
                 "## 相关\n- [[retrieval-augmented-generation]]\n- [[lewis-rag-2020-paper]]\n"),
        "source_raws": ["raw/paper/lewis2020.md"],
    },
    {
        "dir": "sources", "fm": {
            "id": "anthropic-contextual-retrieval", "type": "source",
            "title": "Contextual Retrieval",
            "summary": "Anthropic 方法：给每个 chunk 前置上下文以大幅降检索失败率",
            "aliases": ["Contextual Retrieval"],
            "tags": ["domain/ai/rag", "domain/ai/retrieval", "domain/source/blog"],
            "sources": ["raw/web/contextual.md", "raw/web/finetune-note.md"],
            "status": "stable", "confidence": "high", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# Contextual Retrieval\n\nAnthropic 工程博客方法：embedding/BM25 前给 chunk 前置上下文。\n\n"
                 "## 原文链接\nhttps://www.anthropic.com/engineering/contextual-retrieval\n\n"
                 "## 相关\n- [[retrieval-augmented-generation]]\n- [[build-rag-pipeline]]\n"),
        "source_raws": ["raw/web/contextual.md", "raw/web/finetune-note.md"],
    },
    {
        "dir": "entities", "fm": {
            "id": "lewis-rag-2020-paper", "type": "entity",
            "title": "Lewis et al. 2020 (paper)",
            "summary": "Lewis 2020 RAG 论文 entity 卡（元数据面，摘要唯一放 source 卡）",
            "aliases": ["Lewis 2020 paper"],
            "tags": ["domain/ai/rag"],
            "entity-type": "paper",
            "status": "stable", "confidence": "high", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# Lewis et al. 2020 (paper)\n\n> primary-source: [[lewis-rag-2020]]\n\n"
                 "- authors: Lewis et al.\n- year: 2020\n- venue: NeurIPS\n\n"
                 "## 相关\n- [[lewis-rag-2020]]\n- [[retrieval-augmented-generation]]\n"),
    },
    {
        "dir": "comparisons", "fm": {
            "id": "rag-vs-finetuning", "type": "comparison",
            "title": "RAG vs 微调",
            "summary": "对比 RAG 与微调在成本/延迟/知识更新上的取舍",
            "aliases": ["rag-vs-finetuning"],
            "tags": ["domain/ai/rag", "domain/ai/llm"],
            "compares": ["retrieval-augmented-generation", "fine-tuning"],
            "status": "stable", "confidence": "medium", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# RAG vs 微调\n\n| 维度 | RAG | 微调 |\n|---|---|---|\n"
                 "| 知识更新 | 低成本（换库） | 高成本（重训） |\n| 延迟 | +检索开销 | 无 |\n\n"
                 "## 相关\n- [[retrieval-augmented-generation]]\n- [[fine-tuning]]\n- [[choose-rag-over-finetuning]]\n"),
    },
    {
        "dir": "howtos", "fm": {
            "id": "build-rag-pipeline", "type": "howto",
            "title": "如何搭建 RAG 管线",
            "summary": "搭 RAG 管线的步骤指南：切片/嵌入/检索/重排/生成",
            "aliases": ["howto:rag-pipeline"],
            "tags": ["domain/ai/rag", "domain/workflow"],
            "status": "stable", "confidence": "medium", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# 如何搭建 RAG 管线\n\n## 步骤\n1. 切片\n2. 嵌入\n3. 检索（向量+BM25）\n"
                 "4. 重排\n5. 拼 prompt 生成\n\n"
                 "## 相关\n- [[retrieval-augmented-generation]]\n- [[anthropic-contextual-retrieval]]\n"),
    },
    {
        "dir": "decisions", "fm": {
            "id": "choose-rag-over-finetuning", "type": "decision",
            "title": "决策：用 RAG 而非微调",
            "summary": "决策记录：知识频繁更新场景优先 RAG",
            "aliases": ["adr:rag"],
            "tags": ["domain/ai/rag", "domain/decision"],
            "decision-status": "accepted",
            "status": "stable", "confidence": "medium", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# 决策：用 RAG 而非微调\n\n## 背景\n知识库频繁更新。\n\n## 决策\n采用 RAG，知识更新只换库不重训。\n\n"
                 "## 相关\n- [[rag-vs-finetuning]]\n- [[retrieval-augmented-generation]]\n"),
    },
    {
        "dir": "queries", "fm": {
            "id": "is-rag-the-future", "type": "query",
            "title": "RAG 是 LLM 的未来吗？",
            "summary": "FAQ：RAG 相对微调/长上下文的定位与局限",
            "aliases": ["faq:rag-future"],
            "tags": ["domain/ai/rag", "domain/faq"],
            "question": "RAG 是 LLM 的未来吗？它与长上下文、微调如何分工？",
            "status": "stable", "confidence": "medium", "created": DATE, "updated": DATE, "hash": "",
        },
        "body": ("# RAG 是 LLM 的未来吗？\n\nRAG 与长上下文、微调互补：RAG 管知识更新、长上下文管单次大文档、微调管风格能力。\n\n"
                 "## 相关\n- [[retrieval-augmented-generation]]\n- [[rag-vs-finetuning]]\n"),
    },
]

# topic 卡（三区；zone①②由 _regen_topics_two_zones 在写完成员卡后 canonical 化）
TOPIC = {
    "dir": "topics", "fm": {
        "id": "domain-ai-rag", "type": "topic",
        "title": "主题：domain/ai/rag",
        "summary": "domain/ai/rag 枢纽页，聚合该 tag 下全部成员卡",
        "aliases": ["topic:rag"],
        "tags": ["domain/ai/rag"], "tag-of": "domain/ai/rag",
        "status": "stable", "confidence": "high", "created": DATE, "updated": DATE, "hash": "",
    },
    # 仅 intro + Dataview 锚点 + zone③嵌入；regen 会插入 zone①静态列表
    "body": ("# 主题：domain/ai/rag\n\n"
             "（一句话简介：本页是 domain/ai/rag tag 的枢纽页，聚合该 tag 下全部成员卡。）\n\n"
             "```dataview\nTABLE title, status, confidence\nFROM #domain/ai/rag\n"
             'WHERE file.name != "domain-ai-rag"\nSORT file.name ASC\n```\n\n'
             "## 核心导读（正文嵌入 · 人类精读）\n\n"
             "![[retrieval-augmented-generation]]\n![[lewis-rag-2020]]\n"),
}


# ============================================================================
# frontmatter 序列化（手写极简，SCHEMA §5 序；种子用，非被测对象）
# ============================================================================

_FM_ORDER = ("id", "type", "title", "summary", "aliases", "tags",
             "sources", "entity-type", "tag-of", "compares",
             "decision-status", "question",
             "status", "confidence", "created", "updated", "hash")


def _scalar(v):
    s = v if isinstance(v, str) else str(v)
    if s == "" or s != s.strip() or ": " in s or s.startswith(("[", "{", "-", '"', "'")):
        return '"' + s.replace('"', '""') + '"'
    return s


def _fm_text(fm):
    out = []
    for k in _FM_ORDER:
        if k not in fm:
            continue
        v = fm[k]
        if isinstance(v, list):
            out.append(f"{k}: [{', '.join(_scalar(x) for x in v)}]" if v else f"{k}: []")
        else:
            out.append(f"{k}: {_scalar(v)}")
    return "\n".join(out)


def _write_card(path, fm, body):
    path.write_text(f"---\n{_fm_text(fm)}\n---\n{body}", encoding="utf-8")


# ============================================================================
# 主流程
# ============================================================================

def main():
    if TEST.exists():
        shutil.rmtree(TEST)

    # 目录骨架
    for d in TYPE_DIRS:
        (WIKI / d).mkdir(parents=True, exist_ok=True)
    (RAW / "paper").mkdir(parents=True, exist_ok=True)
    (RAW / "web").mkdir(parents=True, exist_ok=True)
    (TEST / "archive").mkdir(exist_ok=True)

    # config 从 templates 拷到 vault-test 根（committed 内容）；adapters / engine 共用 protocol/adapters
    cfg_src = TEMPLATES_DIR / "config.example"
    if cfg_src.exists():
        shutil.copy(cfg_src, TEST / "config")

    # 写 raw（来源元数据 fm）
    raw_hashes = {}
    for rel, data in RAWS.items():
        p = RAW / rel
        fm_lines = "\n".join(f"{k}: {v}" for k, v in data["fm"].items())
        p.write_text(f"---\n{fm_lines}\n---\n{data['body']}", encoding="utf-8")
        raw_hashes["raw/" + rel.replace("\\", "/")] = compute_file_hash(p)

    # 写非 topic 卡（source 卡 hash 字段填主源 hash）
    for c in CARDS:
        fm = dict(c["fm"])
        if "source_raws" in c:
            fm["hash"] = raw_hashes[c["source_raws"][0]]   # 主源
        _write_card(WIKI / c["dir"] / f"{fm['id']}.md", fm, c["body"])

    # 写 topic 卡（intro + DV 锚 + 嵌入）
    _write_card(WIKI / "topics" / f"{TOPIC['fm']['id']}.md", TOPIC["fm"], TOPIC["body"])

    # canonical 化 topic zone①②（成员反查 + 派生 summary；保证 regen 幂等）
    _regen_topics_two_zones(str(TEST))

    # 建 manifest（content_hash 用落盘字节；source 卡 origin/raw_hashes/adapter_version）
    manifest = {}
    all_cards = CARDS + [TOPIC]
    for c in all_cards:
        slug = c["fm"]["id"]
        ctype = c["fm"]["type"]
        card_path = WIKI / c["dir"] / f"{slug}.md"
        content_hash = hashlib.sha256(card_path.read_bytes()).hexdigest()
        if "source_raws" in c:
            origin = c["source_raws"][0]
            rh = {r: raw_hashes[r] for r in c["source_raws"]}
            raw_type = origin.split("/")[1] if len(origin.split("/")) > 1 else ""
            av = {raw_type: compute_adapter_version(ADAPTERS_DIR, raw_type)} if raw_type else {}
        else:
            origin, rh, av = "manual", {}, {}
        manifest[slug] = {
            "type": ctype, "origin": origin, "raw_hashes": rh,
            "content_hash": content_hash, "adapter_version": av,
            "protocol_version": compute_protocol_version(),
            "last_session": "", "updated": c["fm"]["updated"],
        }
    (TEST / ".compile-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # INDEX（regen_index 机械重组）+ log
    (WIKI / "INDEX.md").write_text(regen_index(str(TEST), ""), encoding="utf-8")
    (WIKI / "log.md").write_text("# log\n", encoding="utf-8")

    # .gitignore（瞬态 / 工具产物不入 seed commit；与 bootstrap_vault 产 vault 的 .gitignore 同构）
    (TEST / ".gitignore").write_text(
        ".session/\n.staging/\n.cache/\n__pycache__/\n.pytest_cache/\n.obsidian/\n",
        encoding="utf-8")

    # git init + 初始 commit（→ 每场景 git diff 作证据）
    subprocess.run(["git", "init", "-q"], cwd=str(TEST), check=True)
    subprocess.run(["git", "-C", str(TEST), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(TEST), "commit", "-q", "-m", "seed"],
                   check=True, env={**__import__("os").environ, "GIT_AUTHOR_NAME": "test",
                                    "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "test",
                                    "GIT_COMMITTER_EMAIL": "t@t"})

    print(f"seed 建成：{TEST}（{len(all_cards)} 卡 + {len(RAWS)} raw）")
    print("验证：python .claude/skills/llm-wiki/engine/lint.py vault-test")


if __name__ == "__main__":
    main()
