#!/bin/bash

# 当发生任何错误时立即退出脚本
set -e

echo "🔒 Starting AWS SSM Secrets Upload..."

# 1. 检查本地是否真的有 .env 文件
if [ ! -f .env ]; then
    echo "❌ Error: .env file not found in the current directory!"
    echo "Please create one and ensure BOT_TOKEN and WEBHOOK_SECRET are set."
    exit 1
fi

# 2. 读取 .env 文件并导出为环境变量 (自动忽略带有 # 的注释行)
export $(grep -v '^#' .env | xargs)

# 3. 检查必要的变量是否为空
if [ -z "$BOT_TOKEN" ] || [ -z "$WEBHOOK_SECRET" ]; then
    echo "❌ Error: BOT_TOKEN or WEBHOOK_SECRET is empty in .env file."
    exit 1
fi

# 4. 执行上传操作 (强制使用 SecureString 加密存储)
echo "Uploading BOT_TOKEN to /zerde/bot/token..."
aws ssm put-parameter \
    --name "/zerde/bot/token" \
    --value "$BOT_TOKEN" \
    --type "SecureString" \
    --overwrite > /dev/null # 将长长的 JSON 输出重定向到黑洞，保持终端清爽

echo "Uploading WEBHOOK_SECRET to /zerde/bot/webhook_secret..."
aws ssm put-parameter \
    --name "/zerde/bot/webhook_secret" \
    --value "$WEBHOOK_SECRET" \
    --type "SecureString" \
    --overwrite > /dev/null

echo "✅ All secrets successfully encrypted and uploaded to AWS Systems Manager!"
