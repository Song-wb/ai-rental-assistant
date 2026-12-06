œ# AI 租房决策与房源调查助理

帮助租房的人整理房源资料、比较个人适配程度，并生成带来源的疑点和看房清单。模型只做摘录和提问，排序由可复现的规则计算。

## 运行

后端：

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

前端另开一个终端：

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 http://127.0.0.1:5173 ，点击「打开课程样例」。样例是四套合成房源，不是真实挂牌。

只启动一个服务时，先在 `frontend` 执行 `npm run build`，再启动上面的 uvicorn，然后打开 http://127.0.0.1:8000 。

没有模型密钥时，页面会标明「样例分析」。要调用真实模型，把 `backend/.env.example` 复制为 `backend/.env`，填入兼容 OpenAI 接口的地址、密钥和模型名。密钥不要写进汇报材料。

测试：

```bash
cd backend
.venv/bin/pytest -q
```

## 项目文档

- [架构设计](docs/architecture.md)
- [需求与范围](docs/scope.md)
- [迭代与协作](docs/delivery-plan.md)
- [汇报幻灯片](docs/presentation/index.html)：用浏览器打开，方向键翻页
- [口述稿](docs/汇报讲稿.md)
- [飞书任务模板](docs/feishu-tasks.csv)

## 第一版技术方案

Vue 3 和 TypeScript 网页前端，Python 和 FastAPI 后端，SQLite 数据库，本地图片存储。评分是确定性规则。样例模式用规则从原文摘录；配置密钥后，摘录改为调用外部多模态接口，分数规则不变。
