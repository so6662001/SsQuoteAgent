# SsQuoteAgent - 钢铁贸易智能报价机器人

面向钢铁贸易公司销售员的 AI 报价助手，支持企业微信和 H5 页面双渠道，通过语音和文字进行智能询价、多轮对话补全信息、库存匹配、差异化报价、还价协商与自动下单。

## 核心功能

- **双渠道接入**：企业微信消息回调 + H5 移动端页面
- **语音 & 文字**：支持语音输入（OpenAI Whisper / 腾讯云 ASR）和文字输入
- **智能解析**：LLM 驱动的 NLP 引擎，从自然语言中提取品类、规格、材质、产地、负差、数量
- **品类配置**：不同品类可配置不同必填字段（如螺纹钢不需要产地，中厚板需要负差）
- **多轮对话**：自动检测缺失信息，引导客户补全
- **智能报价**：根据客户类型（利润客户/价格敏感客户）、采购量、库存情况生成 3 套报价方案
- **替代推荐**：同品类相似规格的替代商品自动推荐
- **还价协商**：支持多轮议价，智能计算让步空间
- **自动下单**：确认后自动生成订单并对接外部 ERP 系统
- **消息通知**：通过企业微信或短信发送订单链接
- **询价合并**：同会话内同品类同规格自动合并

## 技术架构

```
┌─────────────┐     ┌─────────────┐
│  企业微信     │     │   H5 页面    │
│  (回调接口)   │     │  (Vue 3)    │
└──────┬──────┘     └──────┬──────┘
       │                    │
       └────────┬───────────┘
                │
       ┌────────▼────────┐
       │   FastAPI 网关   │
       │  消息路由/分发    │
       └────────┬────────┘
                │
    ┌───────────┼───────────┐
    │           │           │
┌───▼───┐ ┌────▼────┐ ┌────▼────┐
│ ASR   │ │  NLP    │ │ Session │
│语音识别│ │询价解析  │ │会话管理  │
└───┬───┘ └────┬────┘ └────┬────┘
    │          │           │
    └──────────┼───────────┘
               │
      ┌────────▼────────┐
      │   对话编排引擎    │
      │ 状态机/多轮管理   │
      └────────┬────────┘
               │
    ┌──────────┼──────────┐
    │          │          │
┌───▼───┐ ┌───▼───┐ ┌───▼───┐
│品类配置│ │报价引擎│ │订单服务│
│字段校验│ │价格计算│ │ERP对接│
└───────┘ └───────┘ └───────┘
```

## 快速开始

### 后端

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 填入 OPENAI_API_KEY 等配置

# 初始化数据库和示例数据
python seed_data.py

# 启动服务
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### 前端 (H5)

```bash
cd frontend
npm install
npm run dev      # 开发模式
npm run build    # 构建生产版本
```

### Docker (可选)

```bash
docker compose up -d
```

## API 文档

启动后访问 `http://localhost:8000/docs` 查看 Swagger 文档。

### 核心接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/chat/send` | POST | 发送消息（文字/语音） |
| `/api/chat/session/create` | POST | 创建会话 |
| `/api/chat/session/{id}` | GET | 获取会话状态 |
| `/api/wecom/callback` | GET/POST | 企业微信回调 |
| `/api/admin/categories` | GET/POST | 品类管理 |
| `/api/admin/inventory` | GET/POST | 库存管理 |
| `/api/admin/customers` | GET/POST | 客户管理 |
| `/api/admin/orders` | GET | 订单查询 |
| `/api/health` | GET | 健康检查 |

## 对话流程示例

```
用户: 螺纹钢20的100吨，再来点热卷3.0的
机器人: 关于螺纹钢，已识别：Φ20 HRB400E 100吨。
        关于热轧卷板，还需要您补充以下信息：
        1. 请提供材质（如 Q235B、SPHC）
        2. 请提供产地/钢厂（如 沙钢、马钢）
        3. 请提供采购数量（如 100吨）

用户: Q235B 沙钢的 50吨
机器人: [生成报价方案 A/B/C]

用户: A方案 3600行不行
机器人: 您的报价稍低，我们可以给到 3650/吨...

用户: 可以，下单
机器人: 订单已生成！订单号：QO202602191234ABCDEF
```

## 配置说明

### 品类字段配置

在管理后台或数据库中配置每个品类需要哪些必填字段：

| 品类 | 规格 | 材质 | 产地 | 负差 | 数量 |
|------|:----:|:----:|:----:|:----:|:----:|
| 螺纹钢 | ✅ | ✅ | ❌ | ❌ | ✅ |
| 热轧卷板 | ✅ | ✅ | ✅ | ❌ | ✅ |
| 中厚板 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 槽钢 | ✅ | ❌ | ❌ | ❌ | ✅ |

### 报价策略

通过环境变量配置：

- `PROFIT_CUSTOMER_MARGIN`: 利润客户加价比例（默认 8%）
- `PRICE_SENSITIVE_MARGIN`: 价格敏感客户加价比例（默认 3%）
- `MAX_NEGOTIATION_DISCOUNT`: 最大议价折扣（默认 5%）
- `RECOMMENDATION_COUNT`: 推荐方案数量（默认 3）

## 目录结构

```
├── backend/
│   ├── app/
│   │   ├── api/           # API 路由
│   │   │   ├── chat.py    # 聊天/询价接口
│   │   │   ├── wecom.py   # 企业微信回调
│   │   │   └── admin.py   # 管理接口
│   │   ├── core/          # 核心配置
│   │   ├── models/        # 数据模型
│   │   ├── schemas/       # Pydantic 数据传输对象
│   │   ├── services/      # 业务逻辑
│   │   │   ├── asr_service.py         # 语音识别
│   │   │   ├── nlp_service.py         # NLP 询价解析
│   │   │   ├── conversation_engine.py # 对话编排引擎
│   │   │   ├── session_service.py     # 会话管理
│   │   │   ├── category_service.py    # 品类配置
│   │   │   ├── quote_engine.py        # 智能报价引擎
│   │   │   ├── order_service.py       # 订单和通知
│   │   │   └── wecom_service.py       # 企业微信加解密
│   │   ├── utils/
│   │   └── main.py        # FastAPI 应用入口
│   ├── seed_data.py       # 示例数据初始化
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.vue        # H5 页面主组件
│   │   └── main.js
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── README.md
```

## License

MIT
