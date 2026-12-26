"""Practical desks. Each starts with a decision rather than a broad category."""
import re

DESKS = {
    "fiber": (
        "10G 光纤直连", "从发送端到箱体，哪一段真的变了？",
        "用相同帧率、位深和备份要求，分开核对单口带载、单卡带载与箱体尺寸。",
        r"10\s*G(?:b/s)?\b|10G光|光纤直连|all[- ]fiber|HCF10|XA100|10G[- ]",
        ["核实控制器、输出板与接收卡组合", "记录像素宽高、位深和源帧率", "比较转换器、光模块、跳线和备份线路"],
    ),
    "cards": (
        "系统卡与配屏", "换一张卡，旧工程还能直接使用吗？",
        "关注发送卡、接收卡、配屏工具及固件。型号支持、配置能否恢复和显示是否正确需要分别确认。",
        r"接收卡|发送卡|系统卡|配屏|Tessera G1|调屏|固件|控制卡|NovaLCT|LEDSetting|VMP|HCF10|XA100|R8s|receiving card|控制系统软件|二合一|同步控制|HDSet",
        ["保留原始箱体与走线记录", "比对软硬件版本和驱动芯片支持", "分开核对参数、校正系数与重启后的状态"],
    ),
    "image": (
        "画质与驱动", "同一张图，为什么低灰、镜头和肉眼的结果不同？",
        "从驱动 IC、灰阶、色彩校准到拍摄同步，优先看测试条件与复现方法。",
        r"灰阶|灰度精修|色彩校|画质|校正|校准|亮度|驱动芯片|驱动IC|Gamma|画面|thermal|calibrat|灰漂|晶台|聚积|MiP|COB|MBEyes|PWM|低灰",
        ["固定屏亮度、内容和色温", "区分视频帧率、屏体刷新率和相机快门", "记录同批模组、热稳定状态和校正前后画面"],
    ),
    "av": (
        "拼接与分布式", "拼接器、矩阵与分布式 KVM 各自负责什么？",
        "跟踪多路输入、跨屏开窗、坐席管控、AV over IP 与传输接口的变化。",
        r"拼接|拼控|分布式|坐席|席位|矩阵|信号处理|KVM|Brompton|Tessera|AV[ -]?over[ -]?IP|AVoIP|ST ?2110|NDI\b|NetworkHD|HDBaseT|Crestron|指挥|VWC|Cronos|U15Max|视频处理",
        ["按同时显示的信号数核算资源", "验证切换、预监、回显和键鼠控制", "分别测试链路中断与设备故障"],
    ),
    "projects": (
        "工程与备份", "哪条链路断了，现场还要继续亮屏？",
        "从工程案例提取可验证的交付条件，关注异形映射、多屏同步、备份与维护。",
        r"调试|联调|交付|工程|会场|投影|备份|应急|应用案例|项目案例|球幕|裸眼3D|虚拟制作|租赁|影厅|电影屏|演唱会|舞台|异形|柔性|中控|会议室|赛场|卡控|rental|concert|dome|backup|studio",
        ["画出信号、控制和备份三条路径", "保留走线图与可恢复的工程副本", "把切换中断、恢复时间和验收画面写进清单"],
    ),
    "playout": (
        "播控与云平台", "终端在线，怎么知道屏上播对了？",
        "跟踪同异步播放、媒体服务器、云信发、远程管控及其适用机型。",
        r"播控|播放器|播放盒|信发|媒体服务器|Kommander|监控|HDPlayer|云平台|云控|异步全彩|节目|media server|playback|小灰云|A800|诺瓦云",
        ["检查设备型号、平台绑定与权限", "分别验证下发、播放和现场画面", "测试弱网下的缓存、断点恢复与告警"],
    ),
    "business": (
        "经营与渠道", "一项产品或合同能带来多少可持续的业务？",
        "优先看产品结构、真实项目、渠道关系、量产阶段与技术导入。区分计划、合同、交付和收入。",
        r"投资者|披露|公告|调研|季度报告|年度报告|订单|签约|量产|产能|经营|营收|业绩|出货|海外|渠道|中标|供应商|采购|供货|维保|成本|厂房|合作|销售合同|合资|投产|供应链|DACH|采购指南",
        ["分开记录样机、试单、量产和回款", "确认客户是谁、方案由谁集成", "核算安装、培训、备件与售后的全周期成本"],
    ),
    "walls": (
        "屏厂与上下游", "屏厂的下一代箱体，会改变系统卡的哪些要求？",
        "跟踪利亚德、洲明、艾比森及封装、驱动厂商，从屏体项目反看带载、接口、热设计与校正。",
        r"利亚德|Leyard|洲明|Unilumin|艾比森|Absen|京东方|Planar|晶台|聚积|Chipone|驱动芯片|驱动IC|封装|MiP|COB|室外屏|透明屏|灯珠|球幕|租赁屏|LED屏|LED显示屏|影厅",
        ["确认点间距、箱体像素和模组布局", "了解驱动、散热和接口变化", "对照屏厂量产进度与控制系统适配窗口"],
    ),
}
PATTERNS = {name:re.compile(row[3], re.I) for name, row in DESKS.items()}


def desks(events):
    result = {}
    texts = {e["id"]:" ".join([e["title"], e["summary"], *(r["title"] for r in e["reports"])]) for e in events}
    for slug,(name,question,summary,_,checks) in DESKS.items():
        ids = [e["id"] for e in events if PATTERNS[slug].search(texts[e["id"]])
               or (slug == "business" and e.get("control") and e["control"]["signal"] == "经营动向")
               or (slug == "projects" and e.get("control") and e["control"]["signal"] == "项目交付")]
        result[slug] = dict(name=name, question=question, summary=summary, checks=checks, ids=ids)
    return result
