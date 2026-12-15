# supplier-agent：客商准入评分 Agent

这是一个客商（供应商）准入评分服务，用 FastAPI + LangGraph + Gemini 搭建。输入企业的成立年限、注册资本和经营范围后，系统按规则文档打分，再用大模型判断经营范围与本公司主营业务的相关性，最后引用规则条款，给出风险等级和理由。

在 20 条评测用例上做了三轮迭代，风险等级和相关性判断的准确率都从 85% 提升到 100%。这批用例数量少，而且参与了迭代，详见"已知限制和下一步"。

> 规则文档和其中的公司都是虚构的示例。

## 功能

- `POST /score_ai`：主接口，评估一家供应商。返回 `name`、`score`（总分，被一票否决时为空）、`risk_level`（低风险 / 中风险 / 高风险 / 不予准入）和 `reasons`（每一步的理由，大模型引用的条款也写在这里，例如"依据：第十七条"）。规则分、经营范围分等明细保存在数据库里，可以通过 `/history` 查看。
- **一票否决**：经营范围与本公司主营无关时，直接判为"不予准入"（第二十五条）。
- **转人工复核**：结果为高风险，或经营范围"无法判断"时，转人工复核。
- **失败兜底**：大模型调用失败时，经营范围按 0 分处理，规则打分照常进行，接口仍然返回结果。
- `GET /history`：按时间倒序查看历史评分记录，记录保存在 SQLite 中。
- `POST /score`：早期的纯规则版，只看成立年限和注册资本，保留作对照。
- `GET /`：健康检查，返回 `{"status": "ok"}`。

## 设计思路

### 1. 规则能算的交给代码，模糊的交给大模型
成立年限和注册资本都是确定的数字，用代码打分，结果稳定，可以复现。经营范围是自由文本，交给大模型判断。

### 2. 结构化输出，模型不直接给分
大模型的回答用 Pydantic 模型约束：`relevance` 只能从 `Literal["高度相关", "部分相关", "无关", "无法判断"]` 中选一个，再由代码按固定映射换算成分数（30 / 15 / 0 / 0）。这样可以避免模型直接给分带来的不稳定。

### 3. 失败有兜底
程序依次尝试多个候选模型。全部失败时进入 fallback 节点，经营范围按 0 分处理，并记录日志。

### 4. 用 LangGraph 编排流程

```mermaid
flowchart TD
    S([START]) --> R[rule_check<br/>规则打分：成立年限 + 注册资本]
    R --> K[retrieve_rules_node<br/>RAG 检索相关条款 Top-3]
    K --> L[llm_judge<br/>大模型判断经营范围相关性]
    L --> D1{route_after_llm}
    D1 -->|调用失败| F[fallback<br/>经营范围按 0 分]
    D1 -->|无关| V[veto_node<br/>一票否决：不予准入]
    D1 -->|其他| A[aggregate<br/>汇总总分、判定风险等级]
    F --> A
    A --> D2{route_after_aggregate}
    D2 -->|高风险 或 无法判断| H[human_review<br/>转人工复核]
    D2 -->|其他| E([END])
    H --> E
    V --> E
```

每个节点只负责一件事，分支由两个路由函数决定。新增规则时只需要加节点、改路由，其他节点不用动。`run_supplier()` 是公共入口，接口和评测脚本都调用它。

### 5. RAG：让判断有据可查
规则文档按条切分成 27 条，存入 Chroma 向量库。评估时先检索与经营范围最相关的 3 条，放进提示词，要求模型引用条款作答；程序再检查模型引用的条款是否在检索结果里，防止模型编造条款。

### 6. 评测驱动迭代
- 期望结果以规则文档为准，不以代码的输出为准。
- 每改一处，就把整套用例重跑一遍，检查有没有引入新错误。
- 每一轮的结果都保存在 `eval/`，方便对比。

| 版本 | 风险等级准确率 | 相关性准确率 | 主要改动 |
|---|---|---|---|
| v1 | 85% | 85% | 基线 |
| v2 | 95% | 90% | 新增一票否决节点；"无法判断"转人工复核；第十八条写明"兼营化工原料算部分相关" |
| v3 | 100% | 100% | 修复 v2 引入的回归（#2、#17）：在第十七条中写明"主营"的含义 |

> 说明：这 20 条用例参与了迭代，100% 不代表模型在新数据上的表现，见下方"已知限制和下一步"。

### 7. 测试
测试的重点是验证这些分支在出问题时真的能起作用。`test_graph.py` 用 pytest 的 `monkeypatch`，把调用 Gemini 的 `judge_scope` 和计算向量的 `retrieve` 换成替身，覆盖三条路径：

- 大模型调用失败 → 走 fallback，经营范围按 0 分，总分等于规则分；
- 大模型判断"无关" → 一票否决，返回"不予准入"，不计算总分；
- 大模型判断"无法判断" → 经营范围按 0 分，并转人工复核（即使是中风险也会转）。

测试不联网、不消耗 API 额度，几秒钟就能跑完，结果稳定。另外做了反向验证：故意改坏代码，确认测试会失败，避免写出永远通过的测试。

## 已知限制和下一步

- **评测集规模小**：只有 20 条，而且参与了迭代。下一步补充一批没有参与调优的新用例做验证。
- **大模型的回答不固定**：同一家公司多次评估，结果可能不同。下一步对同一批用例重复运行多次，统计结果的一致性。
- **第五章的否决条件尚未实现**：许可证、失信名单、安全事故等条件需要额外的数据，而目前接口只接收成立年限、注册资本、经营范围这几项。
- **注册资本只接收数字**：暂时不支持解析"1.2亿元"这类原始文本。
- **Docker 里的历史记录不持久**：`supplier.db` 没有挂载出来，删除容器后 `/history` 的记录会丢失。下一步给它也加一个 `-v` 挂载。

## 项目结构

| 文件 | 作用 |
|---|---|
| `main.py` | FastAPI 接口 |
| `graph.py` | LangGraph 评分流程（State、节点、路由）；`run_supplier()` 是公共入口 |
| `scoring.py` | 打分规则、Gemini 调用、结构化输出 |
| `db.py` | SQLModel 数据表，保存评分记录 |
| `build_index.py` / `rag.py` | 规则切分、向量化、检索 |
| `run_eval.py` / `show_wrong.py` | 运行评测、查看出错的用例 |
| `eval/` | 评测集和每一轮的结果 |
| `test_graph.py` / `test_main.py` | pytest 测试 |
| `check_gemini.py` | 手动检查 Gemini 能否连通（不在 pytest 里） |
| `docs/客商准入规则.md` | 规则文档（虚构示例） |
| `Dockerfile` | 容器镜像 |

## 技术栈

Python 3.12、FastAPI、Pydantic、LangGraph、Chroma、Google Gemini API、SQLModel / SQLite、pytest、Docker、logging

## 如何运行

### 1. 准备
```bash
git clone https://github.com/jjzbl/supplier-agent.git
cd supplier-agent
python -m venv .venv
source .venv/Scripts/activate      # Windows Git Bash；macOS / Linux 用 source .venv/bin/activate
pip install -r requirements.txt
```

在项目根目录新建 `.env` 文件（已加入 `.gitignore`，不会被提交）：
```
GEMINI_API_KEY=你的 API Key
```

生成规则向量库（`chroma_db/`）：
```bash
python build_index.py
```

### 2. 本地运行
```bash
uvicorn main:app --reload
```
然后在浏览器打开 http://127.0.0.1:8000/docs 调试接口。

### 3. 用 Docker 运行
```bash
docker build -t supplier-agent .
docker run -d -p 8000:8000 --env-file .env -v "$(pwd)/chroma_db:/supplier-agent/chroma_db" supplier-agent
```
- API Key 在运行时通过 `--env-file` 传入，不会打包进镜像（`.dockerignore` 中已排除 `.env`）。注意 `.env` 里的值不要加引号。
- `chroma_db/` 也不打包进镜像（同样在 `.dockerignore` 里），而是用 `-v` 把本机的目录挂载到容器里。所以运行前要先完成第 1 步，生成 `chroma_db/`。规则文档改了以后，只需重新生成向量库，不用重新构建镜像。
- 本机没装 Python 环境的话，也可以直接用容器生成向量库：
  ```bash
  docker run --rm --env-file .env -v "$(pwd)/chroma_db:/supplier-agent/chroma_db" supplier-agent python build_index.py
  ```
- Windows PowerShell 里把 `$(pwd)` 换成 `${PWD}`。

### 4. 测试与评测
```bash
pytest                    # 只跑 test_graph.py 和 test_main.py，不联网，不消耗额度
python run_eval.py        # 会调用 Gemini，消耗 API 额度；结果写入 eval/results.csv
python show_wrong.py      # 列出出错的用例
python check_gemini.py    # 手动检查 Gemini API Key 能否连通（会消耗 1 次额度）
```
