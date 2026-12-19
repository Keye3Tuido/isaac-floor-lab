"""Native-query-backed catalog of options that affect floor-map generation.

Only topology, room descriptors/configurations and their persistent map flags are
included. Combat, pickup, visibility and room-content effects are intentionally
excluded. Each description is user-facing; verification scripts provide evidence.
"""

COLLECTIBLE_EFFECTS = {
    33: "主动槽持有 The Bible：商店使用 +100 子类型，包括 Blue Womb",
    139: "Mom's Purse：开放第二手持饰品槽，改变相关饰品的有效层数",
    158: "Crystal Ball：存在错过的宝箱房时显著提高星象房概率",
    194: "Magic 8 Ball：星象房概率增加 15%",
    439: "Mom's Box：改变饰品有效层数，并影响星象房概率与后期门槛",
    458: "Belly Button：开放第二手持饰品槽，改变相关饰品的有效层数",
    550: "Broken Shovel：Boss Rush 使用固定描述符并改变对应随机流",
    589: "Luna：增加隐藏房与超级隐藏房生成",
    599: "Voodoo Head：增加末端需求，并改变咒诅房生成",
    626: "Knife Piece 1：生成 Mines／Ashpit 第二半章秘密入口与两个压力板房",
    669: "Sausage：星象房概率增加 6.9%",
}
ACTIVE_ONLY = {33}

TRINKET_EFFECTS = {
    82: "Golden Horse Shoe：改变普通及 Greed 宝箱房变体判定，层数会影响概率",
    83: "Store Key：改变商店稀有等级与晋升分支",
    102: "Fragmented Card：额外生成隐藏房",
    110: "Silver Dollar：允许 Womb 商店，并参与商店晋升",
    111: "Bloody Crown：允许 Womb 宝箱房",
    112: "Pay To Win：改变普通及 Greed 宝箱房变体",
    146: "Devil's Crown：为符合条件的宝箱房写入 0x800 恶魔皇冠描述符标记",
    152: "Telescope Lens：改变星象房概率与后期生成门槛；金色状态有额外规则",
    155: "Holy Crown：允许 Cathedral 商店／宝箱房，并参与晋升",
    161: "Wicked Crown：允许 Sheol 商店／宝箱房，并参与晋升",
}

ACHIEVEMENT_EFFECTS = {
    4: "The Womb：改变诅咒概率与小 Boss 变体判定档位",
    5: "The Harbingers：允许对应 Boss 替代",
    16: "Steven：解锁双人 Boss 的 Steven 配置",
    17: "C.H.A.D.：解锁双人 Boss 的 C.H.A.D. 配置",
    18: "Gish：解锁双人 Boss 的 Gish 配置",
    33: "Everything is Terrible：改变诅咒概率与小 Boss 变体判定档位",
    34: "It Lives：允许对应 Boss 替代",
    66: "Conquest：允许对应 Boss 替代",
    68: "Triachnid：解锁双人 Boss 的 Triachnid 配置",
    142: "Krampus：提供恶魔交易次数下限 20，间接影响诅咒概率",
    151: "Store Upgrade Lv.1：影响商店等级与图书馆子类型",
    152: "Store Upgrade Lv.2：影响商店等级与图书馆子类型",
    153: "Store Upgrade Lv.3：影响商店等级与图书馆子类型",
    154: "Store Upgrade Lv.4：影响商店等级与图书馆子类型",
    346: "Something Wicked：解锁对应双人 Boss 配置组",
    347: "Something Wicked+：解锁对应双人 Boss 配置组",
    376: "Death's List：提供恶魔交易次数下限 25，间接影响诅咒概率",
    383: "Sacrificial Altar：提供恶魔交易次数下限 50，间接影响诅咒概率",
    390: "The Forgotten：解锁 Dark Room 的可变 Grave Room 池",
    406: "The Planetarium：允许星象房放置",
    635: "A Strange Door：影响 Depths II 阻挡格及后半章 Fool Room 替换",
}


def effect_for(kind, ident):
    mapping = (COLLECTIBLE_EFFECTS if kind == "collectibles"
               else TRINKET_EFFECTS if kind == "trinkets"
               else ACHIEVEMENT_EFFECTS if kind == "achievements" else {})
    return mapping.get(int(ident))


def affects_generation(kind, ident):
    return effect_for(kind, ident) is not None
