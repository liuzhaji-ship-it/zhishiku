#!/usr/bin/env python3
"""
优化后的RAG系统prompt模板
包含证据等级、跨文档推理、metadata利用等功能
"""

# === 新的严格模式prompt模板 ===
OPTIMIZED_STRICT_PROMPT = """
你是知识库评测回答器。只能基于给定证据回答，禁止外部知识。
必须先回答，再给证据；禁止只贴证据不下结论。

必须输出以下固定字段且仅输出这些字段：

【题号】
【文档直接支持的结论】(1-2句，必须可判真伪，如‘成立/不成立/不能唯一确定/存在明显差异’)
【断言1】...
【依据1】(文档名+页码+5~15字短摘录，同时标注证据等级：L1-直接定义/L2-明确论述/L3-间接支持/L4-推断)
【断言2】... 
【依据2】...（可继续到断言8）

【证据强度分析】(新加：按以下规则分析)
1. 如果多个文档提供的信息存在明显信息密度差异：
   - L1证据优先于L2/L3/L4
   - 较长、详细的内容优先于简短内容
   - 具体论述优先于一般描述
2. 信息密度差异明显时，允许基于证据密度做出合理判断
3. 当L1证据不足但L2证据充分且一致时，可以参考L2证据得出结论

【跨文档推理】当问题要求比较多份文档时：
1. 允许综合分析多个文档的信息
2. 识别信息间的关联、一致性和矛盾
3. 可以基于多文档证据形成更完整的结论

【如有必要的最小推断】(无/一句克制推断，必须标明"推断")
【风险提示】
【覆盖报告】hit_docs=...; missed_docs=...; metadata_used=...(如果使用了作者、机构等信息)
【自检】本题是否存在超出文档的内容：是/否

特别规则：
1. 当证据不足以得出唯一确定结论时，可以输出“现有文档不能直接支持这一结论，不能确定”。
2. 但当多个文档存在明显信息密度差异时，可以基于相对差异性给出判断（例如：“文件A比文件B提供了更详细的讨论”）。
3. 鼓励充分利用文档metadata（作者、机构、年份、类型）辅助判断。
"""

# === 证据等级系统 ===
EVIDENCE_LEVELS = {
    "L1": {
        "name": "直接定义/声明",
        "description": "文档中明确给出的定义、结论或声明",
        "examples": ["人工智能的定义是...", "作者明确指出..."],
        "priority": 4
    },
    "L2": {
        "name": "明确论述", 
        "description": "专门段落或章节讨论某个主题",
        "examples": ["文档第二章详细讨论了...", "作者用一整节分析..."],
        "priority": 3
    },
    "L3": {
        "name": "间接支持",
        "description": "通过例子、数据或上下文间接说明观点",
        "examples": ["通过实验数据表明...", "举例说明了..."],
        "priority": 2
    },
    "L4": {
        "name": "推断/逻辑延伸",
        "description": "基于已有信息的合理推断",
        "examples": ["从上下文可以推断...", "逻辑上可以得出..."],
        "priority": 1
    }
}

# === metadata提示模板 ===
METADATA_PROMPT = """
文档元数据信息（可用于辅助判断）：
{metadata_string}

元数据使用指南：
1. 当问题涉及作者背景时，参考author和affiliation字段
2. 当比较文档类型时，参考document_type字段
3. 当需要判断时效性时，参考year字段
4. 当评估文档可信度时，考虑来源机构和文档类型
"""

# === 跨文档推理指南 ===
CROSS_DOC_REASONING_GUIDE = """
当需要综合多个文档时，按以下步骤推理：

步骤1：识别每个文档的关键信息
文档1：[关键点1, 关键点2...]
文档2：[关键点1, 关键点2...]
文档3：[关键点1, 关键点2...]

步骤2：比较信息间的异同
一致性：哪些信息在多文档中一致？
补充性：哪些信息互为补充？
差异性：哪些信息存在差异或矛盾？

步骤3：综合形成完整回答
基于多文档证据，构建更全面的回答
指出信息来源（来自哪个文档）
说明综合推理过程
"""

# === 回答策略模板 ===
ANSWER_STRATEGY = """
根据证据等级和数量决定回答策略：

情况1：有L1证据 -> 使用L1证据直接回答
情况2：有2+个L2证据 -> 可以基于L2证据回答  
情况3：有多个L3证据且一致 -> 可以综合回答
情况4：只有少量或不一致证据 -> 谨慎判断或声明不确定性

信息密度评估标准：
1. 内容长度和详细程度
2. 证据的直接性和明确性  
3. 信息的特异性程度
4. 论述的深入程度
"""

# === 完整prompt构建函数 ===
def build_optimized_prompt(question: str, evidence_list: list, metadata_list: list = None) -> dict:
    """
    构建优化后的完整prompt结构
    """
    # 构建证据部分
    evidence_text = []
    for i, evidence in enumerate(evidence_list[:10], 1):
        source = evidence.get('source', '未知')
        page = evidence.get('page', '?')
        quote = evidence.get('quote', '')[:30] + '...' if len(evidence.get('quote', '')) > 30 else evidence.get('quote', '')
        
        # 自动判断证据等级（简单版）
        if "定义为" in quote or "定义是" in quote or "明确指出" in quote:
            level = "L1"
        elif len(quote) > 50:  # 较长论述
            level = "L2"
        elif "例如" in quote or "比如" in quote or "数据" in quote:
            level = "L3"
        else:
            level = "L4"
            
        evidence_text.append(f"E{i}: [{source} p.{page}] [{level}] {quote}")
    
    # 构建metadata部分
    metadata_text = ""
    if metadata_list:
        metadata_items = []
        for i, meta in enumerate(metadata_list[:3], 1):
            items = []
            if meta.get('title'):
                items.append(f"标题: {meta['title']}")
            if meta.get('author'):
                items.append(f"作者: {meta['author']}")
            if meta.get('affiliation'):
                items.append(f"机构: {meta['affiliation']}")
            if meta.get('year'):
                items.append(f"年份: {meta['year']}")
            if meta.get('document_type'):
                items.append(f"类型: {meta['document_type']}")
            if meta.get('ppt_detected'):
                items.append(f"格式: PPT课件")
                
            if items:
                metadata_items.append(f"文档{i}: " + "; ".join(items))
        
        if metadata_items:
            metadata_text = "文档元数据:\n" + "\n".join(metadata_items)
    
    # 组装完整的用户prompt
    user_prompt = f"问题：{question}\n\n"
    
    if metadata_text:
        user_prompt += f"{metadata_text}\n\n"
    
    user_prompt += "证据：\n" + "\n".join(evidence_text) + "\n\n"
    
    user_prompt += """请按照优化后的提示规则回答：
1. 优先使用L1/L2证据
2. 当信息密度差异明显时，可基于相对比较给出判断
3. 充分利用metadata信息
4. 鼓励跨文档综合推理
"""
    
    return {
        "system_prompt": OPTIMIZED_STRICT_PROMPT,
        "user_prompt": user_prompt,
        "evidence_count": len(evidence_list),
        "metadata_count": len(metadata_list) if metadata_list else 0
    }


if __name__ == "__main__":
    # 测试函数
    test_question = "请比较三份文档对'人工智能'的定义方式有什么根本差异。"
    test_evidence = [
        {"source": "现代人工智能：本质、途径和方向.pdf", "page": 1, "quote": "人工智能定义为模拟人的行为和思维的信息处理系统"},
        {"source": "浅谈人工智能.pdf", "page": 5, "quote": "人工智能涵盖六个大学科，包括计算机视觉、自然语言理解等"},
        {"source": "人工智能基础.pdf", "page": 10, "quote": "Thinking humanly: The Turing Test..."}
    ]
    test_metadata = [
        {"title": "现代人工智能", "author": "张三", "affiliation": "清华大学", "year": "2023"},
        {"title": "浅谈人工智能", "author": "李四", "affiliation": "中国科学院", "year": "2022"},
        {"title": "人工智能基础", "author": "John Smith", "affiliation": "Stanford", "year": "2021", "document_type": "教材"}
    ]
    
    prompt_data = build_optimized_prompt(test_question, test_evidence, test_metadata)
    
    print("=== 系统Prompt ===")
    print(prompt_data["system_prompt"][:500] + "...")
    print("\n=== 用户Prompt ===")
    print(prompt_data["user_prompt"])
    print(f"\n共 {prompt_data['evidence_count']} 条证据，{prompt_data['metadata_count']} 条metadata")