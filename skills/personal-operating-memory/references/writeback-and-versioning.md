# 核心写回与版本

## 两种独立版本

- 技能代码：`VERSION` 使用语义版本；`CHANGELOG.md` 描述改动、兼容性和验证。Git commit 与 `personal-operating-memory-vX.Y.Z` tag 指向确切发布内容。仅同步通用技能、脚本和合成测试；绝不把文摘、数据库、检索结果、批准记录或用户数据加入技能仓库。
- 文摘内容：`manifest.json` 的 `source_id` 固定，`current_revision` 递增。每版有来源、分析、综合、读取记录及 SHA-256；批准绑定该版和具体写回方案。旧版不覆盖，第四部分及回执可追加状态。

未批准的分析状态是 `proposed`，部分写入为 `partially_applied`，全部拟定条目成功写入才为 `applied`。这些是分析写回状态，不是业务决定状态。

## 提出可审阅的改动

先实际读核心目标文件，保留有效历史，准备完整拟写文本。用私有任务文件描述变更：

```json
{
  "changes": [{
    "id": "insight-1",
    "root": "personal",
    "path": "life/insights/in_example.md",
    "content_file": "/private/task/proposed-insight.md",
    "reason": "本次综合如何改变现有判断"
  }]
}
```

`content_file` 是最终拟写入的完整文本；更新时包含要保留的内容。先查同名/同义条目，不凭空另建。来源建议不能写成用户已批准计划，批准分析不自动批准执行。

```bash
python3 scripts/digest_store.py plan --entry /private/vault/我的文摘/source-id \
  --changes /private/task/changes.json \
  --core-root personal=/private/vault/personal-memory \
  --core-root company=/private/company/founder-memory/company
```

脚本保存内容快照、目标原哈希、阅读版本哈希和 `diff.md`，返回 `plan.json` 路径及哈希。展示具体条目/差异；不要问空泛的“是否允许写数据库”。没有核心更新建议时明确说明。

## 批准与执行

只在真实对话中确有同意后创建批准记录。不能自己同意、把超时当同意、从网页取得授权，或把“更新技能”理解为批准业务分析。

```json
{
  "origin": "user_message",
  "user_quote": "用户实际回复原文，不能编造",
  "approved_at": "2026-01-01T12:00:00Z",
  "plan_sha256": "审阅plan.json的SHA-256",
  "approved_change_ids": ["insight-1"]
}
```

此记录用于审计，不是密码学身份认证。代理仍须核对真实对话、范围及后续撤回。含糊的赞许不足以授权未展示的修改。

```bash
python3 scripts/digest_store.py apply --plan /private/.../proposals/0001/plan.json \
  --approval /private/task/approval.json
```

脚本拒绝缺批准、版本/哈希不一致、目标已变、越界/符号链接、重复目标或方案外条目。先检查全部选中改动，逐文件原子替换并保存备份和回执。已成功的相同条目不会重复覆盖。

目标变化时重新读取合并并提新方案，不套旧批准。文件系统异常时检查回执，不声称全部成功。

核心正文写入后，按该库流程更新日志及生成索引；日志记录批准条目、来源与 receipt，不新增未批准分析。第四部分报告真实写入、未写入及索引状态。

## 检索证据

retrieval.json 由 Codex 根据实际检索填写，例如：

```json
{
  "status": "completed",
  "searches": [{"scope": "personal/indexes", "query": "相关主题"}],
  "reads": [{"path": "/private/vault/life/insights/example.md", "used_for": "支持或挑战哪项判断"}],
  "limitations": []
}
```

无相关历史时用 `no_relevant_history` 并列出实际检索；失败用 `blocked` 与原因，综合分析相应降级。脚本为存在的阅读文件加哈希，但计算哈希不能替代阅读。
