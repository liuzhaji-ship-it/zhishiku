import re

with open(r'C:\Users\xlliu\.openclaw\workspace\zhishku\copd-poc-lite\app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 找到ingest函数
ingest_match = re.search(r'@app\.post\("/ingest"\).*?def ingest\(\):(.*?)(?=@app\.|$)', content, re.DOTALL)

if ingest_match:
    print("=== Ingest函数内容 ===")
    print(ingest_match.group(0)[:1000])
    print("\n=== 剩余长度 ===")
    print(len(ingest_match.group(0)))
else:
    print("未找到ingest函数")