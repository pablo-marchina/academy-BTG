# Notificadores - BTG Intelligence

## Visao Geral

Sistema de notificacao multicanal para alertar sobre oportunidades, anomalias e updates do pipeline.

## Canais Suportados

### Telegram (`notifiers/telegram.py`)
- **Configuracao**: `TELEGRAM_BOT_TOKEN` e `TELEGRAM_CHAT_ID` no `.env`
- **Funcao**: `alertar_melhores_ofertas(ofertas, scores, macro, limite=5, threshold=65.0)`
- **Formato**: Mensagem com resumo das melhores ofertas, scores e taxa

### Slack (`notifiers/slack.py`)
- **Configuracao**: `SLACK_BOT_TOKEN` no `.env`
- **Funcao**: Envia mensagens formatadas para canal do Slack
- **Formato**: Blocks do Slack com ofertas, scores e acoes

### WhatsApp (`notifiers/whatsapp.py`)
- **Configuracao**: `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_APP_SECRET`, `WHATSAPP_WEBHOOK_VERIFY_TOKEN` no `.env`
- **API**: Meta Cloud API
- **Webhook**: `POST /webhook/whatsapp` para receber mensagens

### Webhook Generico (`notifiers/webhook.py`)
- **Configuracao**: `WEBHOOK_URL` no `.env`
- **Funcao**: `notificar_oferta_webhook(oferta, score)` - envia JSON para URL configurada
- **Formato**: `{ "event": "new_offer", "codigo", "emissor", "produto", "score", "taxa" }`

### Roteador Multicanal (`notifiers/multi_channel.py`)
- **Funcao**: `notificar_multicanal(mensagem, canais=None)` - envia para todos ou canais especificos
- **Fallback**: Se um canal falha, tenta os demais

## Alertas por Perfil (`notifiers/profile_alerts.py`)
Dispara alertas personalizados baseados no perfil do investidor (conservador, moderado, agressivo).
