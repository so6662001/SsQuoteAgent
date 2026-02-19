# 钢铁贸易报价机器人

面向钢铁贸易公司销售员的智能报价机器人系统，支持企业微信和H5页面两种渠道，通过语音和文字进行多轮对话完成询价、报价、还价、下单全流程。

## 系统架构

```
┌─────────────┐    ┌─────────────┐
│  企业微信    │    │   H5 页面    │
│ (文字/语音)  │    │ (文字/语音)  │
└──────┬──────┘    └──────┬──────┘
       │                  │
       ▼                  ▼
┌─────────────────────────────────┐
│         FastAPI 后端             │
├─────────────────────────────────┤
│  API 路由层                      │
│  ├── /api/chat/message (统一入口) │
│  ├── /api/wecom/callback         │
│  ├── /api/inventory              │
│  ├── /api/customers              │
│  ├── /api/categories             │
│  └── /api/orders                 │
├─────────────────────────────────┤
│  服务层                          │
│  ├── 对话管理器 (多轮状态机)      │
│  ├── NLP 解析引擎 (LLM + 规则)   │
│  ├── 语音识别服务                 │
│  ├── 库存匹配引擎                 │
│  ├── 智能定价引擎                 │
│  ├── 订单服务                     │
│  └── 通知服务 (企微/短信)         │
├─────────────────────────────────┤
│  数据层                          │
│  ├── 品类配置 (JSON + DB)        │
│  ├── 库存价格表                   │
│  ├── 客户画像                     │
│  └── 订单记录                     │
└─────────────────────────────────┘
```

## 核心功能

### 1. 多渠道接入
- **企业微信**：通过回调接口接收文字和语音消息
- **H5页面**：移动端友好的聊天界面，支持录音和文字输入

### 2. 智能询价解析
- **LLM模式**：调用大语言模型精准解析询价信息（推荐）
- **规则模式**：基于正则和关键词的离线解析（无需API Key）
- 自动识别品类、规格、材质、产地、负差、单重、数量/重量
- 同品类同规格自动合并

### 3. 品类配置化
每个品类独立配置必填/选填字段：

| 品类 | 必填字段 | 选填字段 |
|------|---------|---------|
| 螺纹钢 | 规格、材质、数量/重量 | 产地、负差 |
| 热轧卷板 | 规格、数量/重量 | 材质、产地 |
| H型钢 | 规格、数量/重量 | 材质、产地 |
| 中厚板 | 规格、材质、数量/重量 | 产地、负差 |
| ... | ... | ... |

支持12种钢铁品类，可通过 `config/category_config.json` 或API动态配置。

### 4. 多轮对话补全
信息不完整时自动引导补全：
```
用户: 螺纹钢Φ20
机器人: 还需要补充以下信息：
  - 材质（如HRB400E）
  - 数量或重量（如50吨）

用户: 三级 沙钢 50吨
机器人: 📋 您的询价信息如下：
  螺纹钢 Φ20 HRB400E 沙钢 50吨
  请确认是否正确？
```

### 5. 智能报价（3种方案）
- **方案一 - 精确匹配**：完全符合要求的最优报价
- **方案二 - 性价比方案**：替换产地/批次获得更低价格
- **方案三 - 推荐替代**：相似商品推荐

报价考虑因素：
- 客户类型（利润型 vs 价格敏感型）
- 采购量阶梯折扣
- 客户忠诚度折扣
- 库存充足度
- 最低利润保护

### 6. 还价谈判
- 支持最多3轮还价（可配置）
- 根据客户类型设定不同让利空间
- 支持指定目标价格还价
- 自动计算可接受的折扣区间

### 7. 自动下单
- 确认后自动创建订单
- 调用外部ERP/订单系统API
- 通过企业微信/短信发送订单通知

## 快速开始

### 环境要求
- Python 3.10+
- Node.js 18+

### 本地启动

```bash
# 1. 安装后端依赖
cd backend
pip install -r requirements.txt

# 2. 配置环境变量（可选，不配LLM也能用规则引擎）
cp .env.example .env
# 编辑 .env 填写API Key等配置

# 3. 启动后端
uvicorn app.main:app --reload --port 8000

# 4. 安装前端依赖并启动开发服务器（新终端）
cd frontend
npm install
npm run dev
```

后端启动后会自动初始化数据库和演示数据。

### Docker 部署

```bash
docker-compose up -d
```

### API 文档

启动后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API 接口

### 发送消息（核心接口）
```
POST /api/chat/message
{
    "session_id": "可选，首次不传",
    "channel": "h5",
    "message_type": "text",
    "content": "螺纹钢Φ20 HRB400E 沙钢 50吨"
}
```

### 企业微信回调
```
GET  /api/wecom/callback  (URL验证)
POST /api/wecom/callback  (消息接收)
```

### 库存管理
```
GET  /api/inventory/         (查询库存)
POST /api/inventory/         (新增库存)
POST /api/inventory/batch    (批量导入)
```

### 品类配置
```
GET  /api/categories/        (查询品类)
POST /api/categories/        (新增品类)
PUT  /api/categories/{id}    (更新品类)
```

### 客户管理
```
GET  /api/customers/         (查询客户)
POST /api/customers/         (新增客户)
```

### 订单管理
```
GET  /api/orders/            (查询订单)
GET  /api/orders/{order_no}  (订单详情)
```

## 项目结构

```
├── backend/
│   ├── app/
│   │   ├── api/              # API 路由
│   │   │   ├── chat.py       # 聊天/询价接口
│   │   │   ├── wecom.py      # 企业微信回调
│   │   │   ├── inventory.py  # 库存管理
│   │   │   ├── customer.py   # 客户管理
│   │   │   ├── category.py   # 品类配置
│   │   │   └── order.py      # 订单管理
│   │   ├── core/             # 核心配置
│   │   │   ├── config.py     # 应用配置
│   │   │   └── database.py   # 数据库连接
│   │   ├── models/           # 数据模型
│   │   │   └── models.py     # SQLAlchemy ORM
│   │   ├── schemas/          # Pydantic 模型
│   │   │   └── schemas.py    # 请求/响应模型
│   │   ├── services/         # 业务服务
│   │   │   ├── conversation_manager.py  # 多轮对话管理器
│   │   │   ├── nlp_parser.py            # NLP 询价解析
│   │   │   ├── voice_service.py         # 语音识别
│   │   │   ├── category_service.py      # 品类配置
│   │   │   ├── inventory_matcher.py     # 库存匹配
│   │   │   ├── pricing_engine.py        # 智能定价
│   │   │   └── order_service.py         # 订单/通知
│   │   └── main.py           # FastAPI 应用入口
│   ├── tests/                # 测试
│   ├── requirements.txt      # Python 依赖
│   └── .env.example          # 环境变量模板
├── frontend/
│   ├── src/
│   │   ├── App.vue           # 主应用（聊天界面）
│   │   ├── utils/
│   │   │   ├── api.js        # API 调用封装
│   │   │   └── recorder.js   # 浏览器录音
│   │   └── main.js
│   ├── package.json
│   └── vite.config.js
├── config/
│   └── category_config.json  # 品类配置文件
├── Dockerfile
├── docker-compose.yml
└── README.md
```

## 配置说明

### 品类配置
编辑 `config/category_config.json` 或通过 API 动态管理。每个品类可配置：
- `required_fields`: 必填字段列表
- `optional_fields`: 选填字段列表
- `aliases`: 别名列表（用于NLP识别）
- `spec_pattern`: 规格格式说明

### 报价策略
通过环境变量配置：
- `DEFAULT_PROFIT_MARGIN`: 默认利润率 (5%)
- `MIN_PROFIT_MARGIN`: 最低利润率 (2%)
- `MAX_DISCOUNT_RATE`: 最大折扣率 (8%)
- `NEGOTIATION_MAX_ROUNDS`: 还价最大轮次 (3)

### 客户画像
系统根据客户的历史数据自动分类：
- **利润型客户**：订单金额大，对价格不太敏感，可保持较高利润
- **价格敏感型客户**：经常比价还价，需要给出更有竞争力的价格
- **新客户**：采用默认策略，逐步建立画像
