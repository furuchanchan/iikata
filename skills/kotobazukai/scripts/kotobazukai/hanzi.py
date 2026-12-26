"""日本語の文に出ない漢字（簡体字など）を見つける。

表を持たずに、標準ライブラリの文字コードで判定する。
中国の GB2312 にあり、日本の JIS X 0208（cp932）にも JIS X 0213 にも無い字は、日本の文書では使わない。
髙・﨑・濵・國 のような旧字や異体字は GB2312 に無いか、JIS にあるので、当たらない。
JIS X 0213 には中国の字も一部入っているため、そこは手で選んだ字だけを足す。
"""
from __future__ import annotations

import re
from functools import lru_cache

# JIS にはあるが、日本語の文では使わない字
EXTRA = set("两你佣伙侄份关养减凑凳叠另启吴吵呢咖咱响哎哪啊啡嘻嘿壳奶她币帘帮开异您惊懂扔扯拎拖拼挖挪搞撑旷极构沟沪涉渗灵灾烤甩盼眨瞧瞪砍确碰种离笔筷胳脖腊蜡踢躺达迁运适逛阳阴涂个价无气弃复愿粮荐决况冲划坏盖网广园")
# 旧字として人名に使う事がある字。敬称が続く時は見逃す
NAME_OK = set("步每收")
TRADITIONAL = set("們嗎這您呢吧")
# 字は日本語にもあるが、語としては中国語
WORDS = {"附件": "添付ファイル・添付資料", "貴司": "貴社", "今后": "今後", "以后": "以後", "最后": "最後", "前后": "前後", "其后": "その後",
         "机会": "機会", "机能": "機能", "机器": "機器", "机種": "機種", "信息": "情報", "視頻": "動画", "没有": "ありません",
         "很好": "とても良い", "如果": "もし", "收到": "受け取り", "尽快": "できるだけ早く", "届時": "その際", "及時": "速やかに", "安排": "手配", "謝謝": "ありがとうございます"}
# 「監視頻度」「普及時期」「保安排水」のように、日本語の語の切れ目をまたいで同じ並びになる物があるので、
# 語の頭から始まる時だけを見る。「貴司」は人名（たかし）にもあるので、助詞が続く時だけ
WORD_RE = re.compile(
    r"(?<![一-龥々])(?:貴司(?=[のにへ]|から|より)|(?:届時|及時)(?![一-龥々])|附件(?![一-龥々0-9０-９])|机会(?![議場社])|視頻(?![度繁])"
    + "".join(f"|{w}" for w in WORDS if w not in ("貴司", "届時", "及時", "附件", "机会", "視頻", "今后", "以后", "最后", "前后", "其后"))
    + r")|(?:今后|以后|最后|前后|其后)(?!妃)")

# 会社名・人名として出る時は触らない
COMPANY_RE = re.compile(r"有限公司|公司|集团|集團|股份|控股")
BRANDS = ("华为", "腾讯", "联想", "小米", "比亚迪", "京东", "宁德时代", "字节跳动", "美团", "中兴", "阿里", "网易", "滴滴", "海尔", "长城", "广汽", "吉利", "蔚来", "理想", "顺丰", "拼多多", "微信", "支付宝", "淘宝", "抖音", "小红书", "钉钉", "飞书")
SURNAMES = set("张刘陈杨赵黄吴孙马罗郑谢韩冯邓许叶苏卢贾谭陆韦邹钱严汤龙钟顾贺龚孟邵万龙段雷侯尹黎易常乔赖文庄葛颜倪鲁颜俞颖齐伍颜项关聂阎蒋闫魏吕华祝")
NOT_NAMES = ("许可", "韩国", "顾客", "谢意", "谢罪", "马上", "严重", "严格", "钱款", "关于", "关系", "关联", "华丽", "项目", "齐全", "万一", "文书", "常规")
HONORIFIC_RE = re.compile(r"[ 　]?[一-龥]{0,3}?[ 　]?(?:様|さま|さん|氏|殿|先生|部長|課長|社長|総経理|と申し|です。)")
NAME_BEFORE_RE = re.compile(r"(?:担当|氏名|名前|代表|責任者|連絡先|董事長|総経理)(?:者)?(?:は|：|:|の)?[ 　]*$")

KANJI_RE = re.compile(r"[一-鿿々]+")

_PAIRS = """资資时時间間确確认認发発关関进進设設计計费費议議说説请請问問题題对対应応业業产産务務单単价価报報门門开開动動实実际際现現
给給经経济済结結过過还還运運达達连連选選选選总総为為员員买買卖売货貨质質贵貴赞賛赠贈购購规規则則订訂证証评評识識试試话話该該详詳
语語调調谈談谢謝谁誰变変场場块塊处処备備复復头頭夹夾奖奨导導寻尋尔爾层層岁歳币幣师師带帯帮幇广広库庫应応废廃张張强強归帰录録
态態忆憶忧憂恳懇悬懸愿願户戸执執扩拡扫掃抚撫护護担担拟擬择択挥揮损損换換据拠掷擲摇揺数数断断无無旧旧显顕晓暁暂暫术術机機杂雑权権条条
极極构構枪槍标標栏欄树樹样様桥橋检検楼楼欢歓气気汇匯汉漢沟溝没没泽沢测測浓濃涉渉润潤涨漲渐漸湾湾满満滞滞灭滅灵霊灾災点点炼煉
热熱爱愛状状独独环環电電画画异異疗療盐塩监監盖蓋盘盤着着矿鉱码碼础礎确確离離种種积積称称稳穏穷窮竞競笔筆签簽简簡类類粮糧紧緊纠糾红紅
约約级級纪紀纯純纲綱纳納纵縦纷紛纸紙线線练練组組细細织織终終绍紹络絡绝絶统統继継绩績续続维維综総绿緑缓緩编編缘縁缩縮网網罚罰职職联聯
肃粛胜勝脑脳节節艺芸苏蘇荐薦药薬获獲营営蓝藍虑慮虽雖补補装装见見观観视視览覧觉覚触触订訂计計让譲训訓记記讲講许許论論访訪译訳诉訴诊診词詞诚誠
误誤课課谅諒读読诺諾谨謹负負财財责責败敗账帳贩販贸貿贷貸赏賞赖頼赚儲趋趨跃躍车車转転轮輪软軟轻軽载載较較辅輔辆輌输輸边辺迁遷远遠违違迟遅适適递逓逻邏邮郵
释釈针針钟鐘钢鋼钱銭铁鉄银銀销銷锁鎖错錯键鍵镜鏡长長闭閉闻聞阅閲队隊阳陽阴陰阶階陆陸险険随随隐隠难難雾霧页頁项項顺順须須顾顧预預领領频頻颜顔额額风風飞飛
饭飯饮飲馆館马馬驱駆验験齐斉龄齢龙竜专専东東两両严厳临臨举挙义義习習书書争争于于亚亜亲親亿億仅僅从従仓倉们们优優会会传伝伤傷伦倫侧側侦偵债債
儿児兑兌兴興养養减減净浄冲衝决決况況划画创創删削别別剂剤剧劇办弁劝勧势勢区区医医华華协協压圧厅庁历歴厉厲县県参参双双叶葉号号启啓响響团団园園围囲图図圆円圣聖坏壊坚堅
妇婦孙孫学学宁寧宝宝审審宪憲宽寛宾賓将将尘塵属属岛島岭嶺巩鞏幂冪庆慶弃棄弹弾彻徹惊驚惯慣惩懲愤憤戏戯战戦户戸扬揚护護拥擁挡擋捞撈摄撮摆擺敌敵斗闘时時晋晋步歩每毎收収涂塗
查査盗盗铃鈴颗顆饰飾骑騎骚騒鱼魚鲜鮮鸟鳥鸡鶏黄黄个個欠欠份分您您齿歯虚虚触触证証贝貝贡貢贫貧轨軌闲閑阵陣际際陈陳韩韓韵韻顶頂顿頓飘飄馈饋驻駐骗騙"""
TO_JA = {}
_flat = "".join(_PAIRS.split())
for _a, _b in zip(_flat[::2], _flat[1::2]):
    if _a != _b:
        TO_JA[_a] = _b


def _encodable(ch: str, codec: str) -> bool:
    try:
        ch.encode(codec)
        return True
    except UnicodeEncodeError:
        return False


@lru_cache(maxsize=None)
def is_foreign(ch: str) -> bool:
    """日本の文書では使わない漢字か。"""
    if ch in EXTRA or ch in TRADITIONAL:
        return True
    return _encodable(ch, "gb2312") and not _encodable(ch, "cp932") and not _encodable(ch, "euc_jis_2004")


def to_japanese(word: str) -> str | None:
    """日本の字に直した形。1字でも分からなければ None。"""
    out = "".join(TO_JA.get(c, c) for c in word)
    return None if any(is_foreign(c) for c in out) else out


# 地名。1字だけ日本で使わない字が入る物があり、字の数では日本語への混ざりと見分けられない
PLACES = re.compile("|".join((
    "广州", "广东", "广西", "深圳", "东莞", "苏州", "杭州", "无锡", "宁波", "厦门", "青岛", "济南", "郑州", "长沙", "长春", "沈阳", "贵阳", "贵州", "兰州", "南宁",
    "云南", "陕西", "江苏", "辽宁", "黑龙江", "宁夏", "澳门", "台湾", "重庆", "石家庄", "浦东", "长江", "黄浦", "连云港", "镇江", "扬州", "绍兴", "义乌", "张家港", "张江",
    "临沂", "马鞍山", "芜湖", "烟台", "潍坊", "龙岗", "罗湖", "顺德", "萧山", "滨江", "滨海", "华东", "华南", "华北", "华中", "台州", "温州", "惠州", "常熟", "昆山", "嘉兴")))
ORG_END_RE = re.compile(r"(?:银行|证券|科技|电子|电器|机械|汽车|医院|学院|大学|大厦|酒店|机场|实业|制造|贸易|物流|能源|化工|材料|集成|光电|软件|网络|保险|[省市区县镇乡路街])$")
# 敬称が無くても人名と見てよい、語の頭にはまず来ない姓
CLEAR_SURNAMES = set("刘陈杨赵吴孙郑冯邓苏卢贾谭韦邹龚邵倪颜蒋闫吕魏张")
# 字そのものや、中国語での書き方を示している所
SHOWN_AFTER_RE = re.compile(r"[」』）)\"”]?(?:と|の|は|という|といった)?[^。\n]{0,6}(?:表記|表示|表します|簡体|繁体|中国語|漢字|字体|と書|と読)")
SHOWN_BEFORE_RE = re.compile(r"(?:表記|表示|簡体字?|繁体字?|中国語|中文|現地名|現地語|正式名称|社名|会社名|地名|住所|所在地|宛先|宛名)[^。\n]{0,10}$")
# 日本語の文の部品として使われている印。外国語の表記には付かない
USED_BEFORE_RE = re.compile(r"[ごお]$")
USED_AFTER_RE = re.compile(r"(?:し[まてたなよ]|する|すれ|され|させ|でき|いた[しだ]|致し|頂|くださ|下さ|願[いう])")

# 「ご确认ください」「お问い合わせいたします」のように、敬語の形に両側から直に挟まれた語。中国語の表記では、ありえない。
# 「りんご」「なお」などの終わりの字は、敬語の「ご」「お」ではない
POLITE_BEFORE_RE = re.compile(r"(?:(?<!りん)(?<!いち)(?<!たま)(?<!だん)(?<!さん)(?<!あな)(?<!物か)ご|(?<!な)お)$")
POLITE_AFTER_RE = re.compile(
    r"(?:[いきぎしちみりえけせねべめれ]{1,2}(?:合わ?せ|込み|付け|越し|寄り)?)?"
    r"(?:くださ[いるりっ]|下さ[いるりっ]|いただ[いきくけ]|頂[いきくけ]|いたし(?=ま)|致し(?=ま)|する|し(?:ます|ました|て)|でき(?:ます|ません|る)|にな(?:り|る|っ)|お?願い(?:いた|致|申|し))")
# 字や文面そのものを話題にしている文書。誤りの例として、わざと書いている事がある
ABOUT_WORDS_RE = re.compile(r"簡体|繁体|字体|漢字|中国語|誤字|誤植|誤記|誤変換|誤表|文字化け|原文|文言|表記|(?:^|[（(\s])[誤正][:：）)]|[×✕→⇒]", re.M)


def shows_foreign_text(source: str, foreign) -> bool:
    """字を話題にしているか、外国語の文や語句がそのまま載っている文書か。

    相手の文を「」なしで引いている事があり、直すと引用を変えてしまうので、この文書では断定しない。
    """
    if ABOUT_WORDS_RE.search(source):
        return True
    for part in re.split(r"[。、，．！？!?：:；;（）()「」『』\s]+", source):
        if not re.search(r"[ぁ-んァ-ヴ]", part) and any(map(foreign, part)):
            return True  # かなの無い区切り
        if any(sum(map(foreign, m.group())) > 1 for m in KANJI_RE.finditer(part)
               if not (POLITE_BEFORE_RE.search(part[:m.start()]) or POLITE_AFTER_RE.match(part, m.end()))):
            return True  # 日本で使わない字が続く語句
    return False


def _is_shown(text: str, start: int, run: str) -> bool:
    """中国語の会社名・地名・例として、そのまま示している所か。"""
    end = start + len(run)
    line_start = text.rfind("\n", 0, start) + 1
    before, after = text[line_start:start], text[end:end + 16].split("\n")[0]
    if PLACES.search(run) or (len(run) >= 4 and ORG_END_RE.search(run)):
        return True
    if run[0] in CLEAR_SURNAMES and 2 <= len(run) <= 3:
        return True
    if before[-1:] in ("（", "(") and after[:1] in ("）", ")"):  # 広州（广州）
        return True
    if len(run) == 1 and (before[-1:] in ("・", "、", "「", "/") or after[:1] in ("・", "、", "」", "/")):
        return True
    if SHOWN_AFTER_RE.match(after) or SHOWN_BEFORE_RE.search(before):
        return True
    line_end = text.find("\n", start)
    line = text[line_start:len(text) if line_end < 0 else line_end]
    return not re.search(r"[ぁ-んァ-ヴ]", line) and sum(map(is_foreign, line)) >= 2  # 中国語だけの行


def _is_name(text: str, start: int, run: str) -> bool:
    if COMPANY_RE.search(run) or any(b in run for b in BRANDS):
        return True
    after, before = text[start + len(run):start + len(run) + 12], text[max(0, start - 12):start]
    if any(w in run for w in NOT_NAMES) or "客" in run:
        return False
    honor = bool(re.search(r"(?:様|殿|氏|先生)$", run)) or bool(HONORIFIC_RE.match(after))
    bare = re.sub(r"(?:様|殿|氏|先生|部長|課長|社長)+$", "", run)
    if honor and len(bare) <= 4 and not re.search(r"[者人先位元長]$", bare):
        return True
    # 「担当：张伟」「王 磊」のように、敬称なしで名前だけが置かれている形
    if len(bare) <= 3 and bare[:1] in SURNAMES and NAME_BEFORE_RE.search(before):
        return True
    return bool(re.search(r"[一-龥][ 　]$", before)) and len(bare) <= 2 and honor


def find(text: str, source: str | None = None) -> list[tuple[int, int, str | None, bool]]:
    """(始まり, 終わり, 直し例, 日本語への混ざりと断定できるか) の一覧。

    断定するのは、敬語の形に両側から挟まれた語だけ。隣の字が日本語の漢字かどうかでは、混ざりと、
    中国語の会社名・人名・語句の正しい表記とを見分けられない。

    指摘するのは、日本語の語に1字だけ混ざった形と、「ご」「してください」などで日本語の語として使われている形。
    日本で使わない字が続く所は、中国語の会社名や地名の正しい表記と見分けられないので、触らない。
    """
    hits = []
    certain = not shows_foreign_text(text if source is None else source, is_foreign)
    for m in KANJI_RE.finditer(text):
        run, base = m.group(), m.start()
        bad = [i for i, c in enumerate(run) if is_foreign(c) or c in NAME_OK]
        if bad:
            used = USED_BEFORE_RE.search(text[max(0, base - 1):base]) or USED_AFTER_RE.match(text, base + len(run))
            if _is_name(text, base, run) or not used and (len(bad) > 1 or _is_shown(text, base, run)):
                continue
            # 漢字の列のうち、当たった字を含む語のあたり（前後1字まで）を示す
            s, e = max(0, bad[0] - 1), min(len(run), bad[-1] + 2)
            polite = len(run) <= 2 and POLITE_BEFORE_RE.search(text[:base]) and POLITE_AFTER_RE.match(text, base + len(run))
            hits.append((base + s, base + e, to_japanese(run[s:e]), bool(certain and polite)))
            continue
    for w in WORD_RE.finditer(text):
        if not any(s < w.end() and w.start() < e for s, e, *_ in hits) and not SHOWN_AFTER_RE.match(text, w.end()):
            hits.append((w.start(), w.end(), WORDS[w.group()], False))
    return hits
