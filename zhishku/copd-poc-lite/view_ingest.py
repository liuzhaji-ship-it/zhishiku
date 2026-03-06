import re
import sys

with open(r'C:\Users\xlliu\.openclaw\workspace\zhishku\copd-poc-lite\app.py', 'r', encoding='utf-8') as f:
    content = f.readlines()

# 找到ingest函数的行号
ingest_start = -1
for i, line in enumerate(content):
    if '@app.post("/ingest")' in line:
        ingest_start = i
        break

if ingest_start >= 0:
    # 找到函数结束（下一个@app开头）
    ingest_end = len(content)
    for i in range(ingest_start + 1, len(content)):
        if content[i].strip().startswith('@app.'):
            ingest_end = i
            break
    
    print(f"Ingest function lines: {ingest_start} to {ingest_end}")
    print("=" * 80)
    
    # 输出ingest函数的内容（避免编码问题）
    func_content = content[ingest_start:ingest_end]
    
    # 转换为ASCII安全输出
    for j, line in enumerate(func_content):
        safe_line = line.encode('ascii', errors='replace').decode('ascii')
        print(f"{ingest_start + j:4d}: {safe_line.rstrip()}")
        
    print("=" * 80)
    print(f"Total lines in ingest function: {len(func_content)}")
else:
    print("Could not find ingest function")