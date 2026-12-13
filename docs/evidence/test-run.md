# 自动化测试与多模态评测验证记录

## 2026-12-13 偏好排序与 36 组图文验收

200 项自动化测试全部通过，用时 10.45 秒。新增 24 项，覆盖重要程度与手填权重的一致性、权重变化、硬性条件优先级、同类需求分配和无效输入。Starlette 测试客户端仍有一条 AnyIO 弃用警告。

[36 组图文验收](photo-36-review.md)单独调用模型。预算分组 36/36，独立书房判断 35/36，36 组均生成了核实建议。本轮费用估计为 0.18 元。

## 2026-12-13 五维排序与实拍复测

176 项通过，用时 9.41 秒。新增 25 项覆盖五维权重、硬条件、偏好证据、风险和实拍结果回查。保留四维回归，验证旧项目兼容性。Starlette 测试客户端仍有一条 AnyIO 弃用警告。前端生产构建通过。浏览器实测覆盖切换排序、手调权重、报告、设置必需书房、确认需求与手机端布局。

[实拍图复测](real-photo-review.md)和[三图上传测试](deepseek-e2e-c2758a29.md)使用公开室内照片。此前合成图仅供历史回查。

## 2026-12-13 扩展验收

新增 20 项程序用例，151 项全部通过，6.96 秒，保留一条 AnyIO 弃用警告。真实模型新增 24 条文本、6 组图文，详见[扩展测试记录](extended-evaluation.md)。

## 2026-12-13 DeepSeek 切换后回归

后端 pytest 共 131 项通过，用时 8.00 秒，仍有一条 AnyIO 弃用警告。[DeepSeek 复测明细](deepseek-review.md)含首测、同题复测、另外 18 条文本、三图流程与冲突案例。

## 2026-12-12 本地回归

在 backend 目录中执行 `.\.venv\Scripts\python.exe -m pytest -q`，共 **128 passed**，用时 7.93 秒。Starlette 的测试客户端有一条 AnyIO 接口弃用警告。前端 `npm run build` 通过。

| 测试文件 | 本次收集数 |
| --- | ---: |
| test_scoring.py | 40 |
| test_analyzer_security.py | 20 |
| test_api_edge_cases.py | 9 |
| test_flow.py | 12 |
| test_benchmark_dataset.py | 34 |
| test_decision.py | 13 |

本次按 pytest 收集结果计数，原 115 项中评分与接口套件的历史分项统计有误，合计不变。新增 13 项覆盖月费临界值、通勤硬条件、节省偏好、权重归一化、报告顺序与只读试算。

浏览器验证使用隔离的样例数据目录，覆盖桌面和 375 像素手机视口、三种排序预设、月费试算与手工确认、生成报告、三图上传及解析回显。原 8000 端口的三图案例只读验证了图片、两份历史报告和 901 元试算。汇报 12 页支持键盘翻页和离线打开，PDF 共 12 页。

模型实测继续引用 12 月 7 日的记录，本轮没有重复请求外部模型。下文为历史记录。

## 2026-12-07 基线

- **日期**：2026-12-07
- **代码位置**：`backend/tests`、`samples/eval_dataset.json`、`samples/images/`
- **执行命令**：
  - 全量自动化测试：`cd backend && .\.venv\Scripts\pytest.exe -v`
  - 34 组标注集 + 10 组真实模型对比评测：`cd backend && .\.venv\Scripts\python.exe scripts\run_benchmark.py`
  - 3 图上传 + 多模态全链路 E2E 实测：`cd backend && .\.venv\Scripts\python.exe scripts\live_multimodal_e2e.py`
  - 前端生产构建：`cd frontend && npm run build`
- **总结果**：
  - 后端单元测试、安全测试、接口边界测试与 34 组标注集回归：**115 passed, 0 failed**（耗时 `6.52s`）
  - 前端生产构建：**`vite build` 成功**（`1.31s`）
  - 真实 `gpt-6.1-sol` 10 场景评测 & 3 图多模态端到端：**全部通过**（详情见 [ai-benchmark-report.md](ai-benchmark-report.md) 与 [live-multimodal-e2e.md](live-multimodal-e2e.md)）

---

## 一、115 项自动化测试分布

| 测试套件 | 数量 | 覆盖的核心问题域 |
| --- | :---: | --- |
| `tests/test_scoring.py` | **29** | `plateau_score` 7 个分段边界与异常值、预算压线（`8000` vs `8001`）、已知超预算即 `fail`、反刷分（低完整度高分无法超越完整房源）、动态权重重归一化、全类型 `coerce_field` 校验与推理模型省略 `temperature` |
| `tests/test_analyzer_security.py` | **20** | 6 种中英文/JSON Prompt Injection 变体防御、`validate_output` 幻觉摘录丢弃/非法字段过滤/超长截断、Markdown 代码块 JSON 剥离、`429` 重试、`400` 回退、`503` 限次熔断、超时与非法返回处理、多模态图片 Base64 编码 |
| `tests/test_api_edge_cases.py` | **20** | 乐观锁 `409 Conflict`、改文案保留人工确认值、同版本活动任务防重复计费、进程崩溃 `recover_jobs` 恢复、图片魔数校验/拒 SVG/拒伪装文件/拒 >5MB/拒第 6 张/超大图缩放与剥离 EXIF、删房源清理磁盘、跨项目越权隔离、统一错误信封、`sample-project` 0-Token 严格隔离 |
| `tests/test_flow.py` | **12** | 样例三分组与报告固化、权重翻转、纯手工比较、`stale` 过期隔离、注入按租金算分、失败保留手工字段、清单打勾不改分、BUG-01/BUG-02 回归、Telemetry 看板、清单导出、整租/宠物硬条件 |
| `tests/test_benchmark_dataset.py` | **34** | 24 条文本标注样例（完整、缺杂费、超预算、冲突报价、冲突租赁方式、压线边界、中英文注入）+ 10 组图文多模态标注样例（小窗/墙渍/偏暗/空房/大窗/狭窄过道/复合测试）参数化回归 |
| **合计** | **115** | **115 / 115 全通过（0 failed）** |

---

## 二、真实模型（`m3lab` · `gpt-6.1-sol`）实测证据

- **10 场景对比评测**（[ai-benchmark-report.md](ai-benchmark-report.md)）：Precision `97.2%` / Recall `87.5%` / F1 **`92.1%`**；引文核验率 **`100.0%` (99/99)**；三分组准确率 **`100.0%` (6/6)**；防注入 **`100.0%` (2/2)**；图片反过度推断 **`100.0%` (4/4)**；总消耗 `11,725 tokens` ≈ **`¥0.4391`**（均摊 **`¥0.0439/套`**）。
- **3 图多模态端到端实测**（[live-multimodal-e2e.md](live-multimodal-e2e.md)）：上传 `small_window.jpg`、`wall_stain.jpg`、`empty_room.jpg` 并调 `gpt-6.1-sol` 提取，`15/15` 字段 100% 核验并准确指出小窗采光、墙角暗斑、无家具与防注入告警 4 条线索；清单打勾不改分、人工确认月费后跳入 `pass`、旧报告 100% 固化不变。
