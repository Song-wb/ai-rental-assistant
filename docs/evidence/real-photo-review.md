# 实拍照片复测

复测中，10 组均给出了场景观察和核实动作。原文提到超市与卧室朝向，未提独立书房。第一次有 9 组把书房误判为不满足。调整提示词并增加引文相关性检查后，10 组均保留为待核实。

7 张公开室内实拍照片组成 7 组单图、2 组双图和 1 组三图。每组配同一段课程文案。照片来自不同场所，仅用于测试图文分析。

整租，月租4500元，无额外固定月费，通勤约20分钟。步行五分钟可到超市。卧室朝向小区内部，不靠马路。

两轮合计 20 次调用，40,609 tokens，估算约 0.1004 元。此处统计核实建议是否生成、观察是否包含预设场景词、三个自定义需求的处理结果。相同文字重复测试，不能据此估计对其他文案的准确率。

| 组别 | 实拍图源 | 观察命中词 | 书房初测 | 书房复测 |
|---|---|---|---|---|
| 1 | [淋浴间](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-01ue9n5_4-I) | 淋浴 | 不满足 | 待核实 |
| 2 | [浴缸与花砖](https://unsplash.com/photos/a-bathroom-with-a-sink-toilet-and-shower-b-ruEmtosg8) | 浴缸 | 待核实 | 待核实 |
| 3 | [双台盆浴室](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-uGCNY5CSpPs) | 淋浴 | 不满足 | 待核实 |
| 4 | [厨房](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc) | 厨房 | 不满足 | 待核实 |
| 5 | [阳台与树木](https://unsplash.com/photos/apartment-interior-with-view-of-trees-through-window-eD_4V4VOvS8) | 阳台 | 不满足 | 待核实 |
| 6 | [空房与窗户](https://unsplash.com/photos/a-bright-empty-room-with-a-single-window-mAf42pnEis0) | 窗 | 不满足 | 待核实 |
| 7 | [窗边纱帘](https://unsplash.com/photos/light-streams-through-sheer-curtains-in-a-room-cc_l1L3bsbU) | 窗 | 不满足 | 待核实 |
| 8 | [厨房](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc)、[浴缸与花砖](https://unsplash.com/photos/a-bathroom-with-a-sink-toilet-and-shower-b-ruEmtosg8) | 厨房、浴缸 | 不满足 | 待核实 |
| 9 | [淋浴间](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-01ue9n5_4-I)、[空房与窗户](https://unsplash.com/photos/a-bright-empty-room-with-a-single-window-mAf42pnEis0) | 淋浴、窗 | 不满足 | 待核实 |
| 10 | [阳台与树木](https://unsplash.com/photos/apartment-interior-with-view-of-trees-through-window-eD_4V4VOvS8)、[双台盆浴室](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-uGCNY5CSpPs)、[厨房](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc) | 阳台、淋浴、厨房 | 不满足 | 待核实 |

## 复现与证据

在 backend 下运行 `./.venv/Scripts/python.exe scripts/real_photo_eval.py`，通过真实模型再次调用 10 组。照片与来源表在 samples/real_photos。模型返回经应用校验后写入 JSON，包含摘录、观察、核实动作、图片哈希和用量。

[初测](real-photo-initial.json)　[复测](real-photo-results.json)　[三图上传另测](deepseek-e2e-c2758a29.md)

三图端到端测试独立使用 3,288 tokens，估算 0.0099 元。此前的文本标注集与历史合成图评测单列。