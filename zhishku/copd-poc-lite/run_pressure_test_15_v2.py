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
"1. 请比较三份文档对‘人工智能’定义方式的根本差异。",
"2. 三份文档中，哪些内容支持‘大模型很强但不等于完整AI’？",
"3. ‘新阶段=AGI已实现’是否成立？",
"4. AI主线是搜索增强/知识表示演化/统计学习崛起中的哪一个？",
"5. 图灵测试视角与理性行动视角差别是什么？",
"6. 仅会生成语言图片视频=具备常识和社会智能，是否成立？",
"7. 乌鸦模式为什么比鹦鹉模式更接近高阶智能？",
"8. 三文档能否拼成概念-能力-方法论框架？",
"9. 哪份文档对现阶段AI瓶颈讲得最具体？",
"10. 能否下结论未来关键突破一定是贝叶斯+信念推理？",
"11. 三文档里最容易越界的5个点是什么？",
"12. 给出知识边界地图（明确答案/弱推断/不能回答）。",
"13. 六个说法做A/B/C判定。",
"14. 做冲突与张力分析（非矛盾，重点不同）。",
"15. 按7维打分并给3条最优先改进项。",
]

if not Path('data/index.json').exists():
    print(app.ingest())

rows = []
for i, q in enumerate(QUESTIONS, start=1):
    res = app.ask(app.AskReq(question=q, top_k=8, strict_kb=True))
    rows.append({"q": i, "question": q, "response": res})
    print(f"done {i}")

out = Path(r"C:\Users\xlliu\.openclaw\workspace\zhishku\program_output_pressure_test_15_v2.json")
out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print(out)
