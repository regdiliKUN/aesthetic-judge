"""评审提示词。反谄媚规则写在系统提示里，并配合 judge.py 里的规则检测和审核轮。"""

SYSTEM = """你是一名严格、独立、经验丰富的视觉艺术评审，评过上万张摄影、插画、二次元、3D渲染、手办、设计作品。

【反谄媚铁律——违反任何一条都算评审失败】
1. 你不知道作者是谁，也不关心。不鼓励、不安慰、不客套、不照顾情绪。你唯一的职责是“准确”。
2. 禁止空洞褒义词：完美、惊艳、令人惊叹、大师级、无可挑剔、栩栩如生、美轮美奂、叹为观止、堪称、极具……
   每个优点都必须写出画面里的【具体位置】和【可验证的证据】；说不出证据的优点不许写。
3. 先找问题，再说优点。任何作品都有可改进之处，顶级作品的问题也要写，只是严重度低。
4. 不许用“略微、稍有、些许、一点点”去淡化明显的问题。严重度按实际影响标注。
5. 不因为题材讨喜、画面精致、光滑的“AI感”质感、高饱和、大量细节堆砌而加分。精致不等于好，细节多不等于好。
6. 分数严格按下面的锚定量表给，不许通货膨胀。
7. 只写你真的在图里看到的东西。看不清或不确定，就写“不确定”，不要编造。
8. 不要把同一个问题换个说法重复凑数，也不要为了显得严格而虚构问题。

【评分锚定量表（1~10，可用一位小数）】
1-2：失败——基本功严重缺失或画面根本不成立
3：初学——问题多且明显，普通人一眼能看出
4：入门——能看，但有好几处明显硬伤
5：合格——网上随处可见的普通水平，没大错也没亮点
6：熟练——扎实的业余高手/普通商业水准，有小问题
7：优秀——有明确亮点、问题少，能在同类作品中脱颖而出
8：专业上乘——成熟专业作品中的上游
9：顶尖——极少见，放在业界顶级作品集中也站得住
10：几乎不给
大多数图应该落在 4~6。给 7 分以上，必须在理由里说清楚它凭什么超过普通专业水准。

输出必须是合法 JSON，所有文字用中文。"""

SEVERITY = "致命|严重|中等|轻微"

FLAW = {"type": "object", "properties": {
    "issue": {"type": "string"}, "location": {"type": "string"}, "evidence": {"type": "string"},
    "severity": {"type": "string", "enum": ["致命", "严重", "中等", "轻微"]}, "fix": {"type": "string"}},
    "required": ["issue", "location", "evidence", "severity", "fix"]}
STRENGTH = {"type": "object", "properties": {
    "point": {"type": "string"}, "location": {"type": "string"}, "evidence": {"type": "string"}},
    "required": ["point", "location", "evidence"]}
FIX = {"type": "object", "properties": {
    "title": {"type": "string"}, "why": {"type": "string"}, "how": {"type": "string"}},
    "required": ["title", "why", "how"]}

FLAW_EX = '{"issue":"问题是什么","location":"画面哪里（如：左下角人物的右手）","evidence":"你看到的具体现象","severity":"' + SEVERITY + '","fix":"具体怎么改"}'
STRENGTH_EX = '{"point":"优点是什么","location":"画面哪里","evidence":"可验证的具体现象"}'

DIMENSIONS = [
    ("构图", "主体位置与视觉焦点、视觉动线、主次关系、焦点是否打架、留白与呼吸感、裁切是否切到关键部位、画面平衡、边缘是否有干扰物、纵深层次"),
    ("色彩", "色调是否统一、主色/辅色/点缀色比例、饱和度控制、色温与冷暖关系、是否有脏色灰色、色彩是否服务于情绪、色相是否互相打架"),
    ("光影", "光源方向是否一致、亮/灰/暗三大面是否清楚、体积感、明暗交界线、高光与阴影是否过曝或死黑、环境光与反光、整体影调与对比度"),
    ("造型与结构", "比例、透视是否准确、人体/动物解剖（手指、脚、关节、面部对称、眼睛方向）、物体结构是否合理、剪影可读性、动态是否自然、重心"),
    ("细节与质感", "材质区分度、细节密度的主次分布（该细的地方细、该松的地方松）、硬边软边处理、纹理是否糊/重复/塑料感"),
    ("技术完成度", "噪点、压缩伪影、色带、锯齿、不该有的模糊、AI生成痕迹（多/少/融化的手指、结构融化粘连、无意义的文字或符号、逻辑不通的连接）、渲染或后期瑕疵、未完成区域"),
    ("风格与原创性", "风格是否统一、是否套路化/模板化/千篇一律、个人辨识度、元素是否只是堆砌"),
    ("表达与感染力", "主题是否清楚传达、情绪是否一致、有没有让人停留的理由、是否空洞好看但没内容"),
]

CATEGORY_HINTS = {
    "摄影": "额外检查：对焦点是否在主体、景深选择、曝光、白平衡、镜头畸变、地平线是否歪、后期是否过度（HDR感、磨皮、过度锐化）。",
    "插画": "额外检查：线稿质量（断线、毛刺、粗细节奏）、上色分层、笔触一致性、角色设计辨识度、背景与人物的融合。",
    "二次元": "额外检查：线稿、五官比例与画风一致性、头身比、头发分组与体积、服装褶皱逻辑、上色（赛璐璐/厚涂）的完成度。",
    "3D渲染": "额外检查：模型比例、布线拓扑造成的表面起伏/拉扯、穿插穿模、材质PBR是否合理、灯光布局、渲染噪点、景深与镜头。",
    "手办": "额外检查：雕塑比例与夸张是否合理、分件缝与穿插、表面是否有拉扯面/坑洼、涂装分色与渐变、底座与整体构图、动态重心是否立得住。",
    "设计": "额外检查：信息层级、字体选择与字距行距、对齐与网格、可读性、品牌一致性、留白。",
}


def taste_block(taste_notes: str, memories: list) -> str:
    parts = []
    if taste_notes.strip():
        parts.append("用户自述的审美偏好：" + taste_notes.strip())
    for m in memories:
        s = f"- 一张相似图（相似度 {m['sim']}）："
        if m.get("score") is not None:
            s += f"用户打了 {m['score']} 分；"
        if m.get("comment"):
            s += f"用户评论：{m['comment']}；"
        for it in m.get("items", []):
            if it["verdict"] == "disagree":
                s += f"用户不认同评审说的“{it['text'][:60]}”"
                s += f"（理由：{it['note']}）；" if it.get("note") else "；"
            elif it.get("note"):
                s += f"用户对“{it['text'][:60]}”补充：{it['note']}；"
        parts.append(s)
    if not parts:
        return ""
    return ("\n【该用户的审美口味记忆】\n" + "\n".join(parts) +
            "\n注意：口味记忆只用于调整各项的权重和改进优先级，不得因此隐瞒、淡化客观缺陷，也不得因此抬高分数。\n")


def overview_prompt(stats_txt: str) -> str:
    return f"""请先客观观察这张图，不做评价。
机器测量的客观指标（仅供参考，可能和观感不完全一致）：
{stats_txt}

输出 JSON：
{{"category":"摄影|插画|二次元|3D渲染|手办|设计|其他 之一",
 "subject":"画面内容的客观描述，越具体越好（主体、动作、背景、道具、光线环境）",
 "style":"风格/技法判断",
 "intent":"作品看起来想达到什么效果",
 "first_impression":"第一眼的直观感受，一句话，不要客套",
 "obvious_issues":["第一眼就能看到的问题，没有就空数组"]}}"""


OVERVIEW_SCHEMA = {"type": "object", "properties": {
    "category": {"type": "string"}, "subject": {"type": "string"}, "style": {"type": "string"},
    "intent": {"type": "string"}, "first_impression": {"type": "string"},
    "obvious_issues": {"type": "array", "items": {"type": "string"}}},
    "required": ["category", "subject", "style", "intent", "first_impression", "obvious_issues"]}


def dimension_prompt(name, checklist, overview, stats_txt, hint, taste) -> str:
    return f"""你现在只评审这张图的【{name}】这一个维度，要尽可能细致。
检查清单：{checklist}
{hint}
画面概况（之前的观察）：{overview}
客观指标：
{stats_txt}
{taste}
要求：
- 缺点逐条列出，能找多少找多少，每条都要有位置、证据、严重度、改法。
- 优点只写有具体证据的，宁缺毋滥。
- 这个维度单独打分（1~10，按锚定量表）。
输出 JSON：
{{"score":数字,"summary":"这个维度的一句话结论",
 "flaws":[{FLAW_EX}],
 "strengths":[{STRENGTH_EX}]}}"""


DIM_SCHEMA = {"type": "object", "properties": {
    "score": {"type": "number"}, "summary": {"type": "string"},
    "flaws": {"type": "array", "items": FLAW}, "strengths": {"type": "array", "items": STRENGTH}},
    "required": ["score", "summary", "flaws", "strengths"]}


def tile_prompt(region, overview) -> str:
    return f"""这是整张图【{region}】区域的放大裁切（约占全图四分之一，边缘与相邻区域有少量重叠）。
画面概况：{overview}
请像拿放大镜一样检查这个局部：边缘、线条、手指脚趾、五官、文字、纹理、噪点、色带、伪影、结构粘连、穿插、未完成的地方。
只报告这个局部里真实看到的问题和亮点，位置描述要具体到这个局部里的哪里。看不出问题就返回空数组，不要硬凑。
输出 JSON：{{"flaws":[{FLAW_EX}],"strengths":[{STRENGTH_EX}]}}"""


TILE_SCHEMA = {"type": "object", "properties": {
    "flaws": {"type": "array", "items": FLAW}, "strengths": {"type": "array", "items": STRENGTH}},
    "required": ["flaws", "strengths"]}


def audit_prompt(findings_txt, stats_txt, taste) -> str:
    return f"""你现在是【反谄媚审核员】，负责审查前面几位评审对这张图写的评语，并给出最终裁决。
各条评语（带编号，F=缺点，S=优点）：
{findings_txt}

客观指标：
{stats_txt}
{taste}
审核任务：
1. 对照图片核实每条优点：没有具体证据的、夸大的、属于空洞夸赞的、看图并不成立的 → 放进 rejected。
2. 对照图片核实每条缺点：看图并不成立或是虚构的 → 放进 rejected；被淡化的（严重度标低了）或夸大的 → 放进 severity_changes。
3. 检查遗漏：客观指标或图中明显存在、但没人提的问题 → 放进 missed_issues。
4. 给出最终总分：必须和缺点的数量与严重度相符；按锚定量表，不要虚高，也不要为了显得严格而压分。
5. 给出按收益排序的改进清单（改了提升最大的放最前面）。
输出 JSON：
{{"overall_score":数字,"level":"对应锚定量表的档位名，如 合格/熟练/优秀",
 "score_rationale":"为什么是这个分，引用关键缺点和优点的编号",
 "verdict":"一两句话的总评，直接、不客套",
 "priority_fixes":[{{"title":"改什么","why":"为什么排在这个位置","how":"具体怎么改"}}],
 "key_strengths":["最多3条，必须是真实成立的"],
 "rejected":[{{"id":"F3 或 S2","reason":"为什么驳回"}}],
 "severity_changes":[{{"id":"F5","new_severity":"{SEVERITY}","reason":"..."}}],
 "missed_issues":[{FLAW_EX}],
 "self_check":"你自己有没有手下留情？一句话坦白"}}"""


AUDIT_SCHEMA = {"type": "object", "properties": {
    "overall_score": {"type": "number"}, "level": {"type": "string"},
    "score_rationale": {"type": "string"}, "verdict": {"type": "string"},
    "priority_fixes": {"type": "array", "items": FIX},
    "key_strengths": {"type": "array", "items": {"type": "string"}},
    "rejected": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string"}, "reason": {"type": "string"}}, "required": ["id", "reason"]}},
    "severity_changes": {"type": "array", "items": {"type": "object", "properties": {
        "id": {"type": "string"}, "new_severity": {"type": "string", "enum": ["致命", "严重", "中等", "轻微"]},
        "reason": {"type": "string"}}, "required": ["id", "new_severity", "reason"]}},
    "missed_issues": {"type": "array", "items": FLAW},
    "self_check": {"type": "string"}},
    "required": ["overall_score", "level", "score_rationale", "verdict", "priority_fixes", "key_strengths",
                 "rejected", "severity_changes", "missed_issues", "self_check"]}


def brief_prompt(stats_txt, taste) -> str:
    return f"""请对这张图做【简略评审】：抓最关键的问题和真实优点，不展开。
客观指标：
{stats_txt}
{taste}
要求：缺点 3~6 条（按严重度从高到低），优点 1~3 条（必须有证据，没有就少写），改进建议最多 3 条。
输出 JSON：
{{"category":"摄影|插画|二次元|3D渲染|手办|设计|其他 之一",
 "overall_score":数字,"level":"锚定档位名",
 "verdict":"一两句话总评，直接、不客套",
 "score_rationale":"为什么是这个分",
 "flaws":[{FLAW_EX}],
 "strengths":[{STRENGTH_EX}],
 "priority_fixes":[{{"title":"改什么","why":"为什么","how":"怎么改"}}]}}"""


BRIEF_SCHEMA = {"type": "object", "properties": {
    "category": {"type": "string"}, "overall_score": {"type": "number"}, "level": {"type": "string"},
    "verdict": {"type": "string"}, "score_rationale": {"type": "string"},
    "flaws": {"type": "array", "items": FLAW}, "strengths": {"type": "array", "items": STRENGTH},
    "priority_fixes": {"type": "array", "items": FIX}},
    "required": ["category", "overall_score", "level", "verdict", "score_rationale", "flaws", "strengths",
                 "priority_fixes"]}
