"""Controlled sample listings. Numbers are chosen so the commute-weight demo is visible."""

LEGACY_PREFERENCE = {
    "budget": 8000,
    "commute_limit_minutes": 40,
    "lease_type": "either",
    "lease_hard": False,
    "min_rooms": None,
    "min_area": 40,
    "elevator_preferred": True,
    "pets_required": False,
    "pets_hard": False,
    "amenities": ["洗衣机"],
    "weights": {"cost": 0.35, "commute": 0.35, "living": 0.20, "amenities": 0.10},
}

LEGACY_COMMUTE_WEIGHTS = {"cost": 0.15, "commute": 0.70, "living": 0.10, "amenities": 0.05}

SAMPLE_PREFERENCE = {
    **LEGACY_PREFERENCE,
    "weights": dict.fromkeys(("cost", "commute", "living", "nearby", "environment"), 1),
    "needs": [
        {"text": "附近有超市", "dimension": "nearby", "hard": False},
        {"text": "卧室不临街", "dimension": "environment", "hard": False},
    ],
}
COMMUTE_WEIGHTS = {**SAMPLE_PREFERENCE["weights"], "commute": 4}

LISTINGS = [
    {
        "title": "衡山路两居",
        "source_url": "sample://hengshan",
        "image": True,
        "text": """位置：徐汇区衡山路
户型：两室一厅
整租，2室，70㎡，朝南，楼层：中层，有电梯。
月租6200元，物业费300元/月，押金6200元，押一付三。
可养宠物。家电有洗衣机、空调、冰箱。
通勤约50分钟。
文案称南北通透、采光极好。
配图为公开室内实拍示例。
附近有超市，卧室不临街。
来源：课程合成样例，不是真实挂牌。
""",
    },
    {
        "title": "新江湾一居",
        "source_url": "sample://xinjiangwan",
        "image": False,
        "text": """位置：杨浦区新江湾
户型：一室一厅
整租，1室，38㎡，朝北，楼层：1层，无电梯。
月租4500元，无额外固定月费，押金4500元，押一付一。
不可养宠物。家电有空调，没有洗衣机。
通勤约20分钟。
附近有超市，卧室不临街。
来源：课程合成样例，不是真实挂牌。
""",
    },
    {
        "title": "中山公园一居",
        "source_url": "sample://zhongshan",
        "image": False,
        "text": """位置：长宁区中山公园
户型：一室一厅
整租，1室，50㎡，朝南，楼层：6层，有电梯。
月租5000元，水电费另计，金额未写。押金5000元。
可养宠物。家电有洗衣机、空调。
通勤约30分钟。
附近有超市，卧室不临街。
来源：课程合成样例，不是真实挂牌。
""",
    },
    {
        "title": "南京西路一居",
        "source_url": "sample://nanjingxi",
        "image": False,
        "text": """位置：静安区南京西路
户型：一室一厅
整租，1室，80㎡，朝南，楼层：高层，有电梯。
月租13000元，物业费已含，押金13000元，押一付一。
可养宠物。家电有洗衣机、空调、洗碗机。
通勤约15分钟。
附近有超市，卧室不临街。
来源：课程合成样例，不是真实挂牌。
""",
    },
]
