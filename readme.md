# Supplier Agent：客商准入评分 Agent

## 项目简介
贸易公司在引入新的供应商（客商）时，需要先评估它的风险。
这个项目提供一个 API：输入公司的成立年限、注册资本和经营范围，返回评分、风险等级和每一项的评分理由。

评分流程用 **LangGraph** 编排，包含大模型调用失败时的降级分支和高风险时的人工复核分支；
另外用 **RAG** 把公司的《客商准入规则》做成可检索的知识库，下一步让大模型判断时能引用具体条款。

## 功能
- `POST /score`：纯规则打分，只用成立年限和注册资本，作为对照版本。
- `POST /score_ai`：规则 + 大模型，内部由 LangGraph 流程完成。成立年限、注册资本由代码按规则计算；经营范围由大模型判断与化工贸易的相关程度，再由代码换算成分数。

## 设计思路
**1. 大模型只做判断，分数由代码计算**
最初的版本让大模型按规则直接打总分，测试时发现它把 40 + 30 + 0 算成了 75。
数值计算用代码可以保证完全准确，所以只把"理解经营范围"这种需要语言理解的部分交给大模型。

**2. 保证大模型输出的格式正确**
- 用 `response_schema` 要求 Gemini 按规定的结构返回 JSON；
- 用 Pydantic 的 `model_validate_json` 再次校验，相关程度用 `Literal` 限定为"高度相关 / 部分相关 / 无关"三个值之一。
大模型的输出被当作外部输入，使用前必须校验。

**3. Gemini 不可用时的处理**
准备了一个备用模型列表，某个模型调用失败（如 503 繁忙）或返回格式不合法时，自动换下一个模型重试；
所有模型都失败时，流程不会中断，而是走降级分支（见下）。

**4. 用 LangGraph 编排评分流程**

```
START → rule_check（规则打分）→ llm_judge（大模型判断经营范围）
        ├─ 成功 → aggregate（汇总总分、判定风险等级）
        └─ 失败 → fallback（经营范围按 0 分处理）→ aggregate
aggregate ├─ 高风险 → human_review（转人工复核）→ END
          └─ 中 / 低风险 → END
```

- **降级给 0 分**：大模型没判断出来时按最保守的情况处理，宁可多送人工复核，也不放过有问题的供应商。
- **单独记录 `llm_success`**：只看分数分不清"大模型判断为无关（0 分）"和"大模型没调通（0 分）"，所以用一个字段专门记录调用是否成功，并返回给使用者。
- **评分理由用 reducer 汇总**：`reasons` 字段用 `Annotated[list[str], operator.add]`，每个节点只返回自己的理由，由 LangGraph 拼接；默认的覆盖合并会让后面的节点冲掉前面的理由。
- **每次请求使用新的 thread_id**：加入 checkpointer 后发现，同一个 thread 会把上一家公司的字段和理由带进下一家，所以每次评估用 `uuid` 生成独立的 thread。

**5. RAG：把准入规则做成知识库（进行中）**
- `docs/客商准入规则.md`：参考《危险化学品经营许可证管理办法》等公开法规改写的 26 条示例规则（虚构，仅供演示）。
- `build_index.py`：按条款切分，用 Gemini Embedding（`gemini-embedding-001`）向量化后存入 Chroma；`rag.py`：输入问题，返回最相关的 Top-k 条款。
- 下一步：把检索接进 LangGraph，让大模型判断时附上"依据第 X 条"。

**切分策略对比**：用 4 个固定测试问题，对比三种切分方式，检查正确条款是否进入 Top-3：

| 切分方式 | 块数 | 结果 |
|---|---|---|
| 按条款 | 26 | 4 题的正确条款都进入 Top-3，内容完整，可直接引用条号 |
| 按章节 | 6 | 能找到对的章节，但向量距离变大，且会带入整章无关条款 |
| 按固定 50 字 | 32 | 向量距离最小，但条款被切断：条件和结论分在不同块里，丢失条号 |

结论：规则类文档结构清晰，按条款切分效果最好。距离小不代表有用，评估检索必须看命中的内容。

## 项目结构
| 文件 | 作用 |
|---|---|
| `main.py` | FastAPI 接口 |
| `graph.py` | LangGraph 评分流程（State、节点、路由） |
| `scoring.py` | 打分规则、Gemini 调用 |
| `build_index.py` | 规则文档切分、向量化、写入 Chroma |
| `rag.py` | 检索函数 |
| `test_main.py` | pytest 测试 |

## 技术栈
Python、FastAPI、Pydantic、LangGraph、Chroma、Google Gemini API、pytest

## 如何运行
1. 创建虚拟环境并安装依赖：
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
2. 在项目根目录新建 `.env`，写入 `GEMINI_API_KEY=你的key`
3. 建立规则知识库（只需运行一次，规则文档修改后再运行）：`python build_index.py`
4. 运行 `uvicorn main:app --reload`
5. 打开 http://127.0.0.1:8000/docs 测试
