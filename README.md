# AI 租房决策与房源调查助理

看房前，按照预算、通勤和个人偏好挑出值得去看的房源。看房时，按清单核实费用和房屋条件。看房后，补录实际情况，重新比较候选房源。AI 从房源资料中提取信息，程序按同一套规则计算得分，已生成的报告保留当时的结果。

## 本地快速运行（Windows PowerShell）

### 方式一：单端口生产模式（推荐，省内存、最适合演示）

```powershell
# 1. 安装后端依赖
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. 打包前端（仅首次或修改前端后执行）
cd ..\frontend
npm install
npm run build

# 3. 启动单端口服务
cd ..\backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

启动后访问：
- 产品主界面：`http://127.0.0.1:8000`（点击「导入示例」立即体验）
- 仓库原有演示页：`http://127.0.0.1:8000/slides`（方向键 / 空格翻页）

### 演示重点

1. 点击「导入示例」，在均衡偏好下查看四套房。衡山路两居得 71.75 分，新江湾一居得 66.75 分。生成一份报告，保留看房前的结果。
2. 假设现场发现衡山路的卧室临街。在看房清单里记下观察，排名保持不变。回到项目页，点击「看房后补录」，选择「衡山路两居」，把「卧室不临街」改为「不符合」。
3. 点击「保存并重新筛选」。五项权重不变，衡山路失去居住环境的 20 分，降到 51.75 分。新江湾仍为 66.75 分，升到第一。再生成一份报告，与原报告对照。

### 其他验证场景

- 重新导入示例，切到通勤优先，新江湾以 75.47 分排第一。把单程 40 分钟设为硬上限，只剩新江湾入选。
- 在房源详情中试算固定月费。月预算 7,000 元、租金 6,100 元时，固定月费 900 元刚好达标，901 元超出预算。试算不写入，确认后才保存。
- 点击选房条件，按四档重要程度设置五个维度，也可以手动输入相对权重。自定义需求可设为必须满足。已有房源可在房源信息中确认，也可重新解析原文。风险提示单列。
- [36 组实拍图文测试](docs/evidence/photo-36-review.md)覆盖 18 张照片、36 条不同文案，预算分组 36/36，独立书房判断 35/36。在 backend 下运行 .venv\Scripts\python.exe scripts/expanded_photo_eval.py 可复测，会产生模型费用。
- [早期实拍照片复测](docs/evidence/real-photo-review.md)覆盖 7 张照片和 10 组组合。独立测试命令为在 backend 下运行 .venv\Scripts\python.exe scripts/real_photo_eval.py，会产生模型费用。
- 「导入示例」、试算、改权重与生成报告不调用模型。点击「保存并解析」或「重新解析」可能调用真实模型。请先去掉个人信息。
- [模型评测口径](docs/evidence/ai-benchmark-report.md) · [本轮回归](docs/evidence/test-run.md)

### 方式二：前后端开发热更新模式

后端运行 `uvicorn app.main:app --port 8000`，另开终端在 `frontend` 运行 `npm run dev`，打开 `http://127.0.0.1:5173`。

### DeepSeek Flash 图文解析

默认使用 DeepSeek 官方接口及非思考模式。首次配置时用 backend/.env.example 建立 backend/.env，填入 AI_API_KEY 后重启。既有配置不需要覆盖。没有密钥时自动使用本地规则。导入课程样例不会触发真实调用。

在 backend 目录下执行以下命令会产生 API 费用，评测输入为课程样例。三图流程需先启动本地 8000 端口服务，每次会新建一个演示项目。

~~~powershell
.\.venv\Scripts\python.exe scripts\run_benchmark.py
.\.venv\Scripts\python.exe scripts\check_remaining_text.py
.\.venv\Scripts\python.exe scripts\live_multimodal_e2e.py
~~~

[DeepSeek 复测与分组结果](docs/evidence/deepseek-review.md) · [旧模型基线](docs/evidence/ai-benchmark-report.md)。项目统计按模型分别估算，DeepSeek 采用高峰时段单价作保守估计。

## 自动化测试与仿真走查

```powershell
cd backend
# 运行自动化回归（含 34 组标注回归）
.\.venv\Scripts\pytest.exe -v

# 运行 3 类仿真租客端到端走查脚本
.\.venv\Scripts\python.exe scripts\persona_simulation.py
```

## 开发文档

[需求与范围](docs/scope.md) · [架构设计](docs/architecture.md) · [自动化测试](docs/evidence/test-run.md)
