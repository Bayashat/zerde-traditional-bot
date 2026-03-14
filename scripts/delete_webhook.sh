"""Delete the webhook for a given bot token."""

#!/bin/bash

# Usage:
# chmod +x scripts/delete_webhook.sh
# ./scripts/delete_webhook.sh [bot_token]

BOT_TOKEN=$1

RESPONSE=$(curl -s -X POST "https://api.telegram.org/bot$BOT_TOKEN/deleteWebhook")
echo "📡 Webhook deletion response:"
echo "$RESPONSE" | jq '.' 2>/dev/null || echo "$RESPONSE"
