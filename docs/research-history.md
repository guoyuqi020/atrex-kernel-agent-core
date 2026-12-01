# Reuse historical Ideas and Experiments

Export a frozen, portable directory from an Idea-based Campaign:

```bash
python -m aka.workflow.light.research.history /runs/old-campaign /packages/research-1
```

The destination must not exist. Export reconstructs all versions from the authoritative Catalog,
including linked and unlinked Experiments, documents, archived reference attachments and navigation
indexes. It copies available referenced Gateway Records into `records/<id>.json`. The manifest records
source Campaign, Catalog sequence, counts, SHA-256 file inventory and missing Record IDs. Missing
Experiment attachments fail export instead of silently losing evidence. Legacy Direction Catalogs
require migration first; they are not silently converted.

Add to the usual launch arguments:

```bash
aka optimize ... --research-history-paths /packages/research-1 \
  --research-history-paths /packages/research-2
```

The packages are copied once into the Campaign's `research-history/`. Each Agent workspace receives
an independent projection at `research-history/index.md`, with one namespace per package. Duplicate
original IDs in different packages do not collide. All configured histories are visible from launch,
independent of peer-sharing mode and whether current Idea/Experiment mutation tools are enabled.
Bubblewrap makes the projection read-only; native mode has no OS-level protection.

Resume uses the frozen Campaign copy, so the original package directories can be moved or removed.
Keep the same launch configuration. Replacing packages on an existing Campaign is rejected.
The active `research-library/`, Agent Git, Measurement Store, accepted submissions and token accounting
are unchanged. Imported measurements cannot satisfy current submission gates or become current winners.

The Agent reads historical documents, checks applicability, and cites their paths in new local records.
Importing does not grant ownership of historical IDs. Raw Sessions, private credentials, Reviewer
transcripts, whole Git repositories and unreferenced measurements are not exported. Kernel source is
included only when present in an archived reference attachment or Record; arbitrary source commits
are not made reachable by this feature.

## 中文

先导出历史 Campaign，再通过可重复的 `--research-history-paths` 参数加载一个或多个目录包。
包保存 Idea／Experiment 的版本文档、附件、索引及可获取的引用 Record，保留来源和文件校验值。
历史内容从启动起可见；同步／异步同伴共享水位不影响它。恢复时使用 Campaign 内的固定副本。

Agent 从 `research-history/index.md` 回读历史。历史 ID 只属于对应包，当前运行创建自己的记录并引用
历史文档路径。历史评测不会进入当前成绩或满足提交门禁，复用方案需要在当前题目和硬件上验证。
该功能不修改 Agent Git，也不导入历史 Session 或私有配置。
