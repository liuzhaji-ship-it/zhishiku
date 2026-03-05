# COPD 项目模型与环境变量配置

## 1. 约定环境变量
- `SF_LLM_API_KEY`：SiliconFlow API Key
- `DASHSCOPE_API_KEY`：DashScope API Key

## 2. 推荐 .env（示例）
```env
# ===== LLM =====
SF_LLM_API_KEY=你的SF密钥
SF_BASE_URL=https://api.siliconflow.cn/v1
SF_MODEL=deepseek-ai/DeepSeek-V3.2

# ===== Embedding =====
DASHSCOPE_API_KEY=你的DashScope密钥
DASHSCOPE_EMBED_MODEL=tongyi-embedding-vision-flash

# ===== App =====
APP_NAME=COPD-QA-PoC
KB_NAME=COPD-Med-KB
```

## 3. Dify 控制台配置要点

### 3.1 LLM Provider
- Provider：OpenAI-Compatible（或 Dify 中的 SiliconFlow）
- Base URL：`https://api.siliconflow.cn/v1`
- API Key：`${SF_LLM_API_KEY}`
- Model：`deepseek-ai/DeepSeek-V3.2`

### 3.2 Embedding Provider
- Provider：DashScope
- API Key：`${DASHSCOPE_API_KEY}`
- Model：`tongyi-embedding-vision-flash`

## 4. 验证命令（PowerShell）
```powershell
# 检查变量是否已加载
$env:SF_LLM_API_KEY
$env:DASHSCOPE_API_KEY
```

## 5. 常见问题
- Key 为空：先在系统环境变量中设置并重开终端
- 模型不可用：检查账号权限和模型白名单
- 返回 401/403：优先检查 Key 与 Base URL 是否匹配