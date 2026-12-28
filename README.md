# brand-content-agent

> 低成本品牌内容矩阵与月度传播节奏 · 企业服务与获客 Agent 套件

**业务任务**：可持续运转的低成本品牌内容矩阵与月度传播节奏：选题、一稿多用、排期与复用率核算

**目标用户**：品牌市场负责人、内容运营、增长运营

**一句话能力**：生成选题、多平台一稿多用排期、周产能与复用率核算

## 正式入口（两条，均为真实模型路径）

1. **命令行**
   ```bash
   pip install -r requirements.txt      # 仅标准库，可跳过
   cp .env.example .env
   # 编辑 .env 填入 OPENAI_BASE_URL / OPENAI_API_KEY / OPENAI_MODEL
   python -m app run --input examples/task.json --out output/run
   ```
2. **HTTP API**
   ```bash
   python -m app serve --host 127.0.0.1 --port 8000
   curl -X POST http://127.0.0.1:8000/tasks -H "Content-Type: application/json" \
        -H "Idempotency-Key: demo-001" -d @examples/task.json
   curl http://127.0.0.1:8000/tasks                     # 任务列表（重启后仍可找回）
   curl http://127.0.0.1:8000/tasks/<task_id>           # 查看状态机
   curl http://127.0.0.1:8000/tasks/<task_id>/result    # 取回可验收结果
   curl http://127.0.0.1:8000/tasks/<task_id>/report    # 取回交付报告
   ```

## 执行链

| 步骤 | 实现 | 证据位置 |
|---|---|---|
| 1. 真实模型作出影响执行的业务判断 | `app/agent.py` → `OpenAICompatClient.chat_json`，`app/domain.py` → `decision_prompt` | `output/run/state.json`（`model_decision`） |
| 2. 工具消费模型决策并改变业务对象 | `app/domain.py` → `execute_plan` | `state.json`（`tool_execution`）、`artifact` |
| 3. 真实模型复核业务对象给出修订决定 | `app/domain.py` → `review_prompt` | `state.json`（`model_review`） |
| 4. 工具按复核决定落地产物与量化指标 | `app/domain.py` → `apply_review` / `render_report`；`app/agent.py` → `verify_delivery` 门禁 | `result.json`、`metrics.json`、`report.md`、`state.json`（`delivery_check`、`model_calls`） |

**正式路径不使用模拟模型、固定返回或预制答复**；模型调用失败、决策缺字段、输入不合法、必需产物缺失时明确报错停止并记录修复建议，不会伪成功。HTTP 入口支持 `Idempotency-Key` 重试去重与 `GET /tasks` 任务列表找回。

## 输入与输出

- 输入样例：`examples/task.json`
- 可验收产物：`output/run/result.json`、`output/run/report.md`、`output/run/metrics.json`
- 状态机：`output/run/state.json`（每步提交，可查询与复现）

## 验收（三组用例：正常 / 变化 / 异常）

```bash
python acceptance/run_acceptance.py
python -m unittest discover -s tests -v
```

验收脚本要求真实模型配置；未配置时明确以退出码 2 阻塞，不伪造通过。执行后生成 `output/acceptance/result.json` 与 `report.md`，包含正常 / 变化 / 异常输入（缺字段、非对象载荷）四组用例、变化复测断言、交付产物门禁与失败状态核验。

## 量化业务指标

选题数、发布条数、渠道覆盖率、一稿多用复用率、周产能达标。指标定义在 `app/domain.py` 的 `apply_review`，每次运行写入 `metrics.json`，可按正整数样本量统计。

## 模型配置

通过环境变量或 `.env` 配置任意 OpenAI 兼容服务：

- `OPENAI_BASE_URL`：例如 `https://api.openai.com/v1`、`https://api.deepseek.com/v1`、本地 vLLM 地址
- `OPENAI_API_KEY`：真实密钥
- `OPENAI_MODEL`：模型名

## 文档

- `docs/业务价值与验收指标.md`：业务需求、量化验收口径与持续供给
- `docs/独立复测指南.md`：目标用户独立复测步骤、准备时间、权限与预期产物
- `docs/业务指标采集表.md`：真实业务样本指标采集空白模板（不含虚构数据）
- `docs/L3演示对照.md`：按 Agent2048 v1.1 / 公司 v1.9 口径的逐项对照与演示脚本（明确标注演示/自测口径与 5d 待验证边界）

## 许可

MIT，见 `LICENSE`。
