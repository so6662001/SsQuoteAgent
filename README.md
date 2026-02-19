# 钢铁贸易智能报价机器人 (Steel Quote Bot)

面向钢铁贸易公司销售员的智能报价系统，支持通过企业微信和H5页面进行语音/文字询价，自动完成报价、议价和下单全流程。

## 系统架构

```
客户 ──→ 企业微信 ──→ 回调接口 ──→ ┐
                                      ├──→ InquiryOrchestrator（编排服务）
客户 ──→ H5页面 ──→ WebSocket ──→ ┘        │
                                            ├── VoiceRecognition（语音识别/ASR）
                                            ├── NlpParsing（大模型NLP解析）
                                            ├── Conversation（会话管理/Redis）
                                            ├── InventoryMatch（库存匹配）
                                            ├── PricingStrategy（定价策略）
                                            ├── Order（订单管理）
                                            └── MessageDispatch（消息分发）
```

## 核心功能

### 1. 多渠道询价
- **企业微信**：接收文字/语音消息，自动回复报价
- **H5页面**：WebSocket实时聊天，支持语音录入和文字输入

### 2. 智能解析
- 语音转文字（ASR：腾讯云/阿里云）
- LLM大模型自然语言理解，提取结构化询价信息
- 自动识别品类、规格、材质、产地、负差、单重、数量

### 3. 品类字段配置
不同品类有不同的必填/选填字段，在 `application.yml` 中灵活配置：
- **螺纹钢**：需要品类、规格、材质、数量
- **角钢/槽钢**：需要品类、规格、数量（材质可选）
- **方管/圆管**：需要品类、规格、数量（负差、单重可选）

### 4. 多轮对话补全
信息不完整时自动提示客户补充，直到信息齐全后自动报价

### 5. 智能定价（三方案）
- **方案1**：精确匹配首选方案
- **方案2**：经济替代方案（价格最优）
- **方案3**：库存充足推荐方案（发货最快）

### 6. 客户差异化定价
根据客户类型自动调整加价率：
- 利润客户：+5%
- 价格敏感客户：+2%
- 新客户：+3.5%
- VIP客户：+1.5%
- 大单（>50吨）额外折扣 -1%

### 7. 议价机制
- 支持最多5轮议价
- 根据客户类型和议价轮次动态调整折扣上限
- 价格不低于库存最低售价

### 8. 自动下单
- 客户确认后自动调用外部订单系统API
- 通过企业微信或短信发送订单链接

### 9. 商品自动合并
同一会话中相同品类/规格的商品自动合并数量

## 技术栈

| 组件 | 技术 |
|------|------|
| 框架 | Spring Boot 3.2.5 |
| JDK | Java 21 |
| ORM | MyBatis Plus 3.5.6 |
| 缓存 | Redis + Redisson |
| 实时通信 | WebSocket |
| HTTP客户端 | OkHttp |
| 数据库 | MySQL 8.0 |
| 语音识别 | 腾讯云ASR / 阿里云ASR |
| NLP | OpenAI GPT-4o（兼容API） |
| 工具库 | Hutool, Lombok |

## 高并发设计（支持10000并发）

1. **异步线程池**：
   - `inquiryExecutor`: 核心200，最大500，队列10000
   - `nlpExecutor`: 核心100，最大300
   - `orderExecutor`: 核心50，最大100

2. **Tomcat调优**：
   - max-threads: 500
   - accept-count: 10000
   - max-connections: 10000

3. **数据库连接池（HikariCP）**：
   - 最大连接数100，最小空闲20

4. **Redis连接池**：
   - 最大活跃200

5. **OkHttp连接池**：
   - 连接池200个连接

6. **会话状态缓存**：Redis存储，避免数据库压力

## 快速开始

### 1. 环境要求
- JDK 21+
- Maven 3.8+
- MySQL 8.0+
- Redis 6.0+

### 2. 数据库初始化
```bash
mysql -u root -p < src/main/resources/schema.sql
```

### 3. 配置修改
编辑 `src/main/resources/application.yml`，配置：
- 数据库连接信息
- Redis连接信息
- 企业微信应用凭证
- AI服务API密钥（ASR + LLM）
- 外部订单系统API

### 4. 编译运行
```bash
mvn clean package -DskipTests
java -jar target/steel-quote-bot-1.0.0-SNAPSHOT.jar
```

### 5. 访问
- H5询价页面：`http://localhost:8080/`
- 企业微信回调URL：`http://your-domain/api/wechat/callback`
- 系统状态：`http://localhost:8080/api/admin/status`

## Docker 部署

```bash
docker build -t steel-quote-bot .
docker run -d -p 8080:8080 \
  -e MYSQL_PASSWORD=your_password \
  -e REDIS_HOST=your_redis_host \
  -e LLM_API_KEY=your_api_key \
  steel-quote-bot
```

## 项目结构

```
src/main/java/com/steel/quote/
├── SteelQuoteBotApplication.java    # 启动类
├── config/                          # 配置类
│   ├── CategoryFieldConfig.java     # 品类字段配置
│   ├── WeChatWorkProperties.java    # 企业微信配置
│   ├── AiServiceProperties.java     # AI服务配置
│   ├── WebSocketConfig.java         # WebSocket配置
│   ├── RedisConfig.java             # Redis配置
│   ├── ThreadPoolConfig.java        # 线程池配置
│   ├── OkHttpConfig.java            # HTTP客户端配置
│   └── MybatisPlusConfig.java       # MyBatis Plus配置
├── controller/                      # 控制器
│   ├── WeChatWorkController.java    # 企业微信回调
│   ├── H5InquiryController.java     # H5 REST API
│   ├── OrderController.java         # 订单管理
│   └── AdminController.java         # 管理接口
├── handler/                         # 处理器
│   ├── H5WebSocketHandler.java      # H5 WebSocket处理
│   ├── WebSocketAuthInterceptor.java
│   └── GlobalExceptionHandler.java  # 全局异常处理
├── service/                         # 服务接口
│   ├── InquiryOrchestratorService.java  # 核心编排服务
│   ├── VoiceRecognitionService.java     # 语音识别
│   ├── NlpParsingService.java           # NLP解析
│   ├── ConversationService.java         # 会话管理
│   ├── InventoryMatchService.java       # 库存匹配
│   ├── PricingStrategyService.java      # 定价策略
│   ├── OrderService.java                # 订单服务
│   ├── WeChatWorkService.java           # 企业微信服务
│   ├── SmsService.java                  # 短信服务
│   ├── MessageDispatchService.java      # 消息分发
│   └── impl/                            # 服务实现
├── model/
│   ├── entity/   # 数据库实体
│   ├── dto/      # 数据传输对象
│   ├── enums/    # 枚举
│   └── vo/       # 视图对象
├── repository/   # MyBatis Mapper
└── util/         # 工具类

src/main/resources/
├── application.yml    # 应用配置
├── schema.sql         # 数据库建表脚本
└── static/
    └── index.html     # H5询价页面
```

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/api/wechat/callback` | 企业微信URL验证 |
| POST | `/api/wechat/callback` | 企业微信消息回调 |
| POST | `/api/h5/inquiry` | H5 REST询价接口 |
| GET | `/api/h5/conversation/{channelId}` | 获取会话历史 |
| POST | `/api/order/{id}/status` | 更新报价状态 |
| GET | `/api/admin/status` | 系统状态 |
| WebSocket | `/ws/chat` | H5实时聊天 |
