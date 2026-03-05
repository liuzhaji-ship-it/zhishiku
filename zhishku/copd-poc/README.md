# COPD PoC 开工目录

## 目录说明
- `docker-compose.yml`：PoC基础依赖（pgvector/redis/nginx）
- `.env.example`：模型与密钥环境变量模板

## 开工步骤
1. 复制环境变量
   - `.env.example` -> `.env`
2. 填写密钥
   - `SF_LLM_API_KEY`
   - `DASHSCOPE_API_KEY`
3. 启动基础依赖
   - `docker compose up -d`
4. 启动 Dify
   - 使用官方 Dify compose，并接入本 `.env`
5. 导入测试文档
   - `X:\zhishku` 下三份 PDF

## Dify 内配置
- LLM: SiliconFlow / deepseek-ai/DeepSeek-V3.2
- Embedding: DashScope / tongyi-embedding-vision-flash
