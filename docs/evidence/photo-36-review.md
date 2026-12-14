# 36 组实拍图文测试

2026-12-13 · 预算分组 36/36，独立书房判断 35/36，36 组都生成了核实建议。

本轮用 18 张 Unsplash 实拍室内照片配 36 条课程房源文案。单图 18 组，双图 12 组，三图 6 组。照片重复组合，不代表 36 套真实房源。每种预算结果与每种书房描述交叉测试，各 4 组。

- 预算上限为每月 8,000 元。程序根据模型提取的费用判断是否符合预算。符合、待确认、超预算各 12 组。
- 独立书房属于偏好。写明有书房的 12 组和未提书房的 12 组都符合预期。写明没有的 12 组中有 11 组正确。P28 的“未设置独立书房”被判为待核实。
- 每组观察里都能找到对应场景的关键词，并附有核实建议。这项检查无法衡量每个物体识别得是否准确。
- 本轮 36 次模型调用共 75,289 tokens，按项目配置估算 0.1820 元。自动化测试单独统计，见[测试记录](test-run.md)。

[测试输入](../../samples/photo_cases_36.json) · [评测脚本](../../backend/scripts/expanded_photo_eval.py) · [原始结果](photo-36.json)

| 编号 | 公开照片 | 预算预期 | 预算结果 | 书房预期 | 书房结果 |
|---|---|---|---|---|---|
| P01 | [0.jpg](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-01ue9n5_4-I) | 符合预算 | 符合预算 | 有 | 有 |
| P02 | [1.jpg](https://unsplash.com/photos/a-bathroom-with-a-sink-toilet-and-shower-b-ruEmtosg8) | 待确认 | 待确认 | 待核实 | 待核实 |
| P03 | [2.jpg](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-uGCNY5CSpPs) | 超预算 | 超预算 | 有 | 有 |
| P04 | [3.jpg](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc) | 待确认 | 待确认 | 待核实 | 待核实 |
| P05 | [12.jpg](https://unsplash.com/photos/apartment-interior-with-view-of-trees-through-window-eD_4V4VOvS8) | 超预算 | 超预算 | 有 | 有 |
| P06 | [13.jpg](https://unsplash.com/photos/a-bright-empty-room-with-a-single-window-mAf42pnEis0) | 符合预算 | 符合预算 | 没有 | 没有 |
| P07 | [14.jpg](https://unsplash.com/photos/light-streams-through-sheer-curtains-in-a-room-cc_l1L3bsbU) | 超预算 | 超预算 | 没有 | 没有 |
| P08 | [20.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-ZwTh4VjHB5A) | 符合预算 | 符合预算 | 待核实 | 待核实 |
| P09 | [21.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-yfYN_AqmEQ4) | 待确认 | 待确认 | 有 | 有 |
| P10 | [22.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-nightstand-and-lamp-pI3xSWs2oBU) | 符合预算 | 符合预算 | 待核实 | 待核实 |
| P11 | [24.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-a-coffee-table-Xm05JhDvNVk) | 超预算 | 超预算 | 没有 | 没有 |
| P12 | [25.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-coffee-table-Y3wxiPsvxeI) | 待确认 | 待确认 | 没有 | 没有 |
| P13 | [28.jpg](https://unsplash.com/photos/a-washer-and-dryer-in-a-small-room-xKZWuQGHhDY) | 待确认 | 待确认 | 有 | 有 |
| P14 | [29.jpg](https://unsplash.com/photos/a-laundry-room-with-a-washer-and-dryer-UdeE15v7SZc) | 符合预算 | 符合预算 | 没有 | 没有 |
| P15 | [32.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-a-chair-zYrzrhyA0xo) | 超预算 | 超预算 | 待核实 | 待核实 |
| P16 | [33.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-chair-in-a-room-tOEoam0-aQw) | 超预算 | 超预算 | 没有 | 没有 |
| P17 | [36.jpg](https://unsplash.com/photos/a-small-balcony-with-a-table-and-chairs-bmC3ps4i3X4) | 待确认 | 待确认 | 待核实 | 待核实 |
| P18 | [37.jpg](https://unsplash.com/photos/small-balcony-with-white-chair-near-city-buildings-during-daytime-CRTuYvjuwg8) | 符合预算 | 符合预算 | 有 | 有 |
| P19 | [32.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-a-chair-zYrzrhyA0xo)、[20.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-ZwTh4VjHB5A) | 符合预算 | 符合预算 | 待核实 | 待核实 |
| P20 | [33.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-chair-in-a-room-tOEoam0-aQw)、[25.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-coffee-table-Y3wxiPsvxeI) | 待确认 | 待确认 | 没有 | 没有 |
| P21 | [37.jpg](https://unsplash.com/photos/small-balcony-with-white-chair-near-city-buildings-during-daytime-CRTuYvjuwg8)、[21.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-yfYN_AqmEQ4) | 超预算 | 超预算 | 有 | 有 |
| P22 | [3.jpg](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc)、[24.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-a-coffee-table-Xm05JhDvNVk) | 待确认 | 待确认 | 有 | 有 |
| P23 | [29.jpg](https://unsplash.com/photos/a-laundry-room-with-a-washer-and-dryer-UdeE15v7SZc)、[1.jpg](https://unsplash.com/photos/a-bathroom-with-a-sink-toilet-and-shower-b-ruEmtosg8) | 符合预算 | 符合预算 | 没有 | 没有 |
| P24 | [12.jpg](https://unsplash.com/photos/apartment-interior-with-view-of-trees-through-window-eD_4V4VOvS8)、[14.jpg](https://unsplash.com/photos/light-streams-through-sheer-curtains-in-a-room-cc_l1L3bsbU) | 超预算 | 超预算 | 待核实 | 待核实 |
| P25 | [3.jpg](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc)、[13.jpg](https://unsplash.com/photos/a-bright-empty-room-with-a-single-window-mAf42pnEis0) | 超预算 | 超预算 | 没有 | 没有 |
| P26 | [0.jpg](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-01ue9n5_4-I)、[28.jpg](https://unsplash.com/photos/a-washer-and-dryer-in-a-small-room-xKZWuQGHhDY) | 符合预算 | 符合预算 | 有 | 有 |
| P27 | [36.jpg](https://unsplash.com/photos/a-small-balcony-with-a-table-and-chairs-bmC3ps4i3X4)、[22.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-nightstand-and-lamp-pI3xSWs2oBU) | 待确认 | 待确认 | 待核实 | 待核实 |
| P28 | [21.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-yfYN_AqmEQ4)、[2.jpg](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-uGCNY5CSpPs) | 符合预算 | 符合预算 | 没有 | 待核实 |
| P29 | [32.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-a-chair-zYrzrhyA0xo)、[24.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-a-coffee-table-Xm05JhDvNVk) | 超预算 | 超预算 | 待核实 | 待核实 |
| P30 | [25.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-coffee-table-Y3wxiPsvxeI)、[37.jpg](https://unsplash.com/photos/small-balcony-with-white-chair-near-city-buildings-during-daytime-CRTuYvjuwg8) | 待确认 | 待确认 | 有 | 有 |
| P31 | [13.jpg](https://unsplash.com/photos/a-bright-empty-room-with-a-single-window-mAf42pnEis0)、[3.jpg](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc)、[0.jpg](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-01ue9n5_4-I) | 待确认 | 待确认 | 没有 | 没有 |
| P32 | [20.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-ZwTh4VjHB5A)、[29.jpg](https://unsplash.com/photos/a-laundry-room-with-a-washer-and-dryer-UdeE15v7SZc)、[36.jpg](https://unsplash.com/photos/a-small-balcony-with-a-table-and-chairs-bmC3ps4i3X4) | 超预算 | 超预算 | 有 | 有 |
| P33 | [14.jpg](https://unsplash.com/photos/light-streams-through-sheer-curtains-in-a-room-cc_l1L3bsbU)、[25.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-coffee-table-Y3wxiPsvxeI)、[1.jpg](https://unsplash.com/photos/a-bathroom-with-a-sink-toilet-and-shower-b-ruEmtosg8) | 符合预算 | 符合预算 | 待核实 | 待核实 |
| P34 | [33.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-chair-in-a-room-tOEoam0-aQw)、[22.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-nightstand-and-lamp-pI3xSWs2oBU)、[28.jpg](https://unsplash.com/photos/a-washer-and-dryer-in-a-small-room-xKZWuQGHhDY) | 超预算 | 超预算 | 待核实 | 待核实 |
| P35 | [21.jpg](https://unsplash.com/photos/a-bedroom-with-a-bed-and-a-night-stand-yfYN_AqmEQ4)、[24.jpg](https://unsplash.com/photos/a-living-room-with-a-couch-and-a-coffee-table-Xm05JhDvNVk)、[2.jpg](https://unsplash.com/photos/a-bathroom-with-a-toilet-sink-and-shower-uGCNY5CSpPs) | 符合预算 | 符合预算 | 有 | 有 |
| P36 | [12.jpg](https://unsplash.com/photos/apartment-interior-with-view-of-trees-through-window-eD_4V4VOvS8)、[32.jpg](https://unsplash.com/photos/a-desk-with-a-computer-and-a-chair-zYrzrhyA0xo)、[3.jpg](https://unsplash.com/photos/a-kitchen-with-a-stove-sink-and-refrigerator-sk3bpMWLjFc) | 待确认 | 待确认 | 没有 | 没有 |
