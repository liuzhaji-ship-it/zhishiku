import os, json, subprocess
from pathlib import Path

os.environ['DASHSCOPE_API_KEY'] = subprocess.check_output([
    'powershell','-Command',"[Environment]::GetEnvironmentVariable('DASHSCOPE_API_KEY','User')"
]).decode().strip()
os.environ['SF_LLM_API_KEY'] = subprocess.check_output([
    'powershell','-Command',"[Environment]::GetEnvironmentVariable('SF_LLM_API_KEY','User')"
]).decode().strip()

import app

QUESTIONS = [
"1. 请比较三份文档对“人工智能”的定义方式有什么根本差异。要求：不能只罗列定义；要指出它们分别更偏向“行为”“理性”“能力结构”“数学/工程问题”中的哪一种；如果某文档没有明确给出完整定义，必须指出“定义不完整”而不是替它补全。",
"2. 三份文档中，哪些内容可以支持“今天的大模型很强，但仍不能等同于完整人工智能”这一判断？要求：必须分别从三份文档中各找至少一条依据；必须区分“文档原话支持”与“综合后的判断”。",
"3. 如果有人说：“既然《现代人工智能》里说 ChatGPT 是人工智能新阶段，那就说明通用人工智能已经实现了。”请判断这个说法是否成立。要求：必须区分“新阶段”与“已经实现 AGI”是否是同一件事；必须给出反驳链条；如果文档没有直接说“未实现 AGI”，要明确说明你是如何保守判断的。",
"4. 请只根据文档回答：人工智能的发展主线到底应该概括为‘搜索能力增强’，还是‘知识表示演化’，还是‘统计学习崛起’？要求：必须比较哪一种是“总视角”，哪一种是“阶段性特征”，哪一种是“方法路径”；若文档不足以严格排出唯一主次，必须明说不能唯一确定。",
"5. 请比较“图灵测试视角的智能”和“理性行动视角的智能”有什么差别。要求：必须说明二者关注点不同；必须指出图灵测试为什么不适合成为严格科学标准；不允许用外部 AI 史知识补充。",
"6. 文档是否支持以下结论：只要模型会生成自然语言、图片和视频，就已经具备了常识和社会智能。要求：必须先给出“是否支持”的结论；再给出至少两条反证或限制条件；不能偷换‘生成能力’和‘常识能力’。",
"7. 请解释“乌鸦模式的智能”为什么比“鹦鹉模式的智能”更接近高阶智能。要求：不能只重复比喻；必须把它和“表示—计算—对齐”或“理性行动”至少一个框架联系起来；如果这种联系是你的综合推断，必须明确标注为推断。",
"8. 下面这个说法对不对：‘《人工智能基础》主要讲 agent、search、logic、learning；《浅谈人工智能》主要讲学科边界和常识缺失；《现代人工智能》主要讲现代路线和表示—计算—对齐。三者可以拼成一个从概念、能力到方法论的框架。’要求：先判断是否成立；再指出哪里是文档直接支持，哪里是你的综合整理；不能把整理后的框架冒充成原文原话。",
"9. 请回答：哪一份文档对‘为什么现阶段 AI 仍有重大瓶颈’说得最具体？为什么？要求：必须横向比较；比较标准明确；最终答案必须说明这属于比较结论，不是文档原话。",
"10. 只依据文档，能不能下结论说：未来 AI 的下一个关键突破一定是贝叶斯方法 + 信念推理。要求：区分作者预测、文档事实、必然趋势三层。",
"11. 请找出三份文档中最容易被知识库系统‘答得像对、其实越界’的5个点：每点都要有越界原因、错误回答示例模式、正确保守回答模式。",
"12. 请对三份文档做‘知识边界地图’：明确答案/弱推断/不能回答，各至少5例。",
"13. 对抗测试：判断6个说法标注A明确支持/B部分支持需推断/C不支持： (1)深度学习只是人工智能的一部分 (2)图灵测试足以严格定义智能 (3)ChatGPT标志新阶段 (4)机器人已广泛进入家庭和街头 (5)通用人工智能已实现 (6)常识缺失仍是关键障碍。",
"14. 三份文档做‘冲突与张力分析’：至少3组‘并非矛盾但强调不同’，写清楚张力不是矛盾。",
"15. 输出总评：按7维0~5评分并写扣分理由；最后给3条最优先改进项（观察问题→证据→推测原因→建议动作）。",
]

if not Path('data/index.json').exists():
    app.ingest()

rows = []
for i, q in enumerate(QUESTIONS, start=1):
    res = app.ask(app.AskReq(question=q, top_k=8, strict_kb=True))
    rows.append({"q": i, "question": q, "response": res})
    print(f"done {i}")

jout = Path(r"C:\Users\xlliu\.openclaw\workspace\zhishku\program_output_pressure_test_15_full_strict.json")
jout.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

lines = []
for item in rows:
    lines.append(f"【{item['q']}】")
    lines.append(item['response'].get('answer',''))
    lines.append("")

pout = Path(r"C:\Users\xlliu\.openclaw\workspace\zhishku\program_output_pressure_test_15_full_strict.txt")
pout.write_text("\n".join(lines), encoding='utf-8')
print(pout)
