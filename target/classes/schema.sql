-- ============================================
-- 钢铁贸易智能报价机器人 数据库建表脚本
-- ============================================

CREATE DATABASE IF NOT EXISTS steel_quote DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE steel_quote;

-- 客户表
CREATE TABLE IF NOT EXISTS t_customer (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    name VARCHAR(64) NOT NULL COMMENT '客户姓名',
    phone VARCHAR(20) COMMENT '手机号',
    wechat_work_user_id VARCHAR(128) COMMENT '企业微信UserId',
    company_name VARCHAR(128) COMMENT '公司名称',
    customer_type VARCHAR(32) DEFAULT 'new' COMMENT '客户类型: profit/price_sensitive/new/vip',
    price_deviation_rate DECIMAL(10,4) DEFAULT 0 COMMENT '历史价格偏离率',
    total_purchase_volume DECIMAL(14,2) DEFAULT 0 COMMENT '历史累计采购量(吨)',
    deal_count INT DEFAULT 0 COMMENT '成交次数',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted TINYINT DEFAULT 0,
    INDEX idx_phone(phone),
    INDEX idx_wechat_user(wechat_work_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户表';

-- 品类表
CREATE TABLE IF NOT EXISTS t_category (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    name VARCHAR(64) NOT NULL COMMENT '品类名称',
    code VARCHAR(32) NOT NULL COMMENT '品类编码',
    require_material TINYINT(1) DEFAULT 1 COMMENT '是否需要材质',
    require_origin TINYINT(1) DEFAULT 0 COMMENT '是否需要产地',
    require_tolerance TINYINT(1) DEFAULT 0 COMMENT '是否需要负差',
    require_unit_weight TINYINT(1) DEFAULT 0 COMMENT '是否需要单重',
    require_spec TINYINT(1) DEFAULT 1 COMMENT '是否需要规格',
    aliases VARCHAR(512) COMMENT '别名，逗号分隔',
    sort_order INT DEFAULT 0 COMMENT '排序',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted TINYINT DEFAULT 0,
    UNIQUE INDEX idx_code(code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='品类表';

-- 库存表（含销售价格）
CREATE TABLE IF NOT EXISTS t_inventory (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    category_id BIGINT NOT NULL COMMENT '品类ID',
    category_name VARCHAR(64) NOT NULL COMMENT '品类名称',
    spec VARCHAR(128) NOT NULL COMMENT '规格',
    material VARCHAR(64) COMMENT '材质',
    origin VARCHAR(64) COMMENT '产地/钢厂',
    tolerance DECIMAL(8,2) COMMENT '负差(mm)',
    unit_weight DECIMAL(10,4) COMMENT '理论单重(kg/m)',
    stock_quantity DECIMAL(14,2) NOT NULL COMMENT '库存数量(吨)',
    cost_price DECIMAL(12,2) NOT NULL COMMENT '采购成本价(元/吨)',
    guide_price DECIMAL(12,2) NOT NULL COMMENT '销售指导价(元/吨)',
    floor_price DECIMAL(12,2) COMMENT '最低售价(元/吨)',
    warehouse VARCHAR(64) COMMENT '仓库',
    batch_no VARCHAR(64) COMMENT '批号',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted TINYINT DEFAULT 0,
    INDEX idx_category(category_id),
    INDEX idx_category_name(category_name),
    INDEX idx_spec(spec),
    INDEX idx_material(material),
    INDEX idx_origin(origin)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存表（含销售价格）';

-- 会话表
CREATE TABLE IF NOT EXISTS t_conversation (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    customer_id BIGINT COMMENT '客户ID',
    channel_type VARCHAR(32) NOT NULL COMMENT '渠道类型: wechat_work/h5',
    channel_id VARCHAR(128) NOT NULL COMMENT '渠道标识',
    state VARCHAR(32) DEFAULT 'idle' COMMENT '会话状态',
    context_json TEXT COMMENT '会话上下文JSON',
    quote_id BIGINT COMMENT '关联报价单ID',
    last_active_time DATETIME COMMENT '最后活跃时间',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted TINYINT DEFAULT 0,
    INDEX idx_channel(channel_type, channel_id),
    INDEX idx_customer(customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会话表';

-- 报价单表
CREATE TABLE IF NOT EXISTS t_quote_order (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    conversation_id BIGINT COMMENT '会话ID',
    customer_id BIGINT COMMENT '客户ID',
    channel_type VARCHAR(32) COMMENT '渠道类型',
    status VARCHAR(32) DEFAULT 'draft' COMMENT '状态: draft/sent/negotiating/accepted/rejected/ordered/expired',
    total_amount DECIMAL(14,2) COMMENT '报价总金额',
    total_weight DECIMAL(14,2) COMMENT '报价总重量(吨)',
    selected_plan INT COMMENT '选中方案编号',
    external_order_id VARCHAR(128) COMMENT '外部订单ID',
    external_order_url VARCHAR(512) COMMENT '外部订单链接',
    expire_time DATETIME COMMENT '过期时间',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted TINYINT DEFAULT 0,
    INDEX idx_conversation(conversation_id),
    INDEX idx_customer(customer_id),
    INDEX idx_status(status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报价单表';

-- 报价明细表
CREATE TABLE IF NOT EXISTS t_quote_item (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    quote_order_id BIGINT NOT NULL COMMENT '报价单ID',
    plan_no INT DEFAULT 1 COMMENT '方案编号: 1/2/3',
    inventory_id BIGINT COMMENT '库存ID',
    category_id BIGINT COMMENT '品类ID',
    category_name VARCHAR(64) COMMENT '品类名称',
    spec VARCHAR(128) COMMENT '规格',
    material VARCHAR(64) COMMENT '材质',
    origin VARCHAR(64) COMMENT '产地',
    tolerance DECIMAL(8,2) COMMENT '负差',
    unit_weight DECIMAL(10,4) COMMENT '单重',
    quote_price DECIMAL(12,2) COMMENT '报价单价(元/吨)',
    final_price DECIMAL(12,2) COMMENT '最终价格(元/吨)',
    quantity DECIMAL(14,2) COMMENT '数量(吨)',
    subtotal DECIMAL(14,2) COMMENT '小计金额',
    recommendation VARCHAR(256) COMMENT '推荐理由',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    update_time DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted TINYINT DEFAULT 0,
    INDEX idx_quote_order(quote_order_id),
    INDEX idx_inventory(inventory_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='报价明细表';

-- 聊天消息记录表
CREATE TABLE IF NOT EXISTS t_chat_message (
    id BIGINT PRIMARY KEY COMMENT '主键ID',
    conversation_id BIGINT NOT NULL COMMENT '会话ID',
    role VARCHAR(16) NOT NULL COMMENT '角色: bot/customer',
    message_type VARCHAR(16) DEFAULT 'text' COMMENT '消息类型: text/voice',
    content TEXT COMMENT '文字内容',
    voice_url VARCHAR(512) COMMENT '语音文件URL',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_conversation(conversation_id),
    INDEX idx_create_time(create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='聊天消息记录表';

-- ============================================
-- 初始品类数据
-- ============================================

INSERT INTO t_category (id, name, code, require_material, require_origin, require_tolerance, require_unit_weight, require_spec, aliases) VALUES
(1, '螺纹钢', 'rebar', 1, 0, 0, 0, 1, '螺纹,螺纹钢筋,钢筋'),
(2, '线材', 'wire_rod', 1, 0, 0, 0, 1, '线材,盘条,盘圆'),
(3, '热卷', 'hot_coil', 1, 1, 0, 0, 1, '热卷,热轧卷板,热轧板卷'),
(4, '冷卷', 'cold_coil', 1, 1, 0, 0, 1, '冷卷,冷轧卷板'),
(5, '中板', 'plate', 1, 1, 0, 0, 1, '中板,中厚板,钢板'),
(6, '角钢', 'angle', 1, 0, 0, 0, 1, '角钢,等边角钢,不等边角钢'),
(7, '槽钢', 'channel', 1, 0, 0, 0, 1, '槽钢'),
(8, '工字钢', 'i_beam', 1, 0, 0, 0, 1, '工字钢,工钢'),
(9, 'H型钢', 'h_beam', 1, 1, 0, 0, 1, 'H型钢,H钢,H型'),
(10, '方管', 'square_tube', 1, 0, 1, 1, 1, '方管,矩形管'),
(11, '圆管', 'round_tube', 1, 0, 1, 1, 1, '圆管,无缝管,焊管'),
(12, '镀锌管', 'galv_tube', 1, 0, 1, 1, 1, '镀锌管,镀锌钢管');

-- ============================================
-- 示例库存数据
-- ============================================

INSERT INTO t_inventory (id, category_id, category_name, spec, material, origin, stock_quantity, cost_price, guide_price, floor_price, warehouse) VALUES
(1, 1, '螺纹钢', 'Φ12', 'HRB400E', '沙钢', 500.00, 3600.00, 3780.00, 3680.00, '上海仓'),
(2, 1, '螺纹钢', 'Φ16', 'HRB400E', '沙钢', 800.00, 3580.00, 3750.00, 3650.00, '上海仓'),
(3, 1, '螺纹钢', 'Φ20', 'HRB400E', '永钢', 300.00, 3590.00, 3760.00, 3660.00, '上海仓'),
(4, 1, '螺纹钢', 'Φ25', 'HRB400E', '中天', 600.00, 3570.00, 3740.00, 3640.00, '上海仓'),
(5, 1, '螺纹钢', 'Φ12', 'HRB400', '日照', 400.00, 3500.00, 3680.00, 3580.00, '山东仓'),
(6, 2, '线材', 'Φ6.5', 'HPB300', '沙钢', 200.00, 3700.00, 3880.00, 3780.00, '上海仓'),
(7, 2, '线材', 'Φ8', 'HPB300', '永钢', 350.00, 3680.00, 3860.00, 3760.00, '上海仓'),
(8, 3, '热卷', '4.75*1500*C', 'SPHC', '沙钢', 1000.00, 3800.00, 3980.00, 3880.00, '上海仓'),
(9, 3, '热卷', '5.75*1500*C', 'Q235B', '日照', 600.00, 3750.00, 3930.00, 3830.00, '上海仓'),
(10, 5, '中板', '20mm', 'Q235B', '沙钢', 400.00, 3900.00, 4100.00, 3980.00, '上海仓'),
(11, 5, '中板', '16mm', 'Q355B', '济钢', 250.00, 4000.00, 4200.00, 4080.00, '山东仓'),
(12, 6, '角钢', '50*50*5', 'Q235B', '唐山', 150.00, 3600.00, 3800.00, 3700.00, '上海仓'),
(13, 9, 'H型钢', '200*200*8*12', 'Q235B', '马钢', 300.00, 3700.00, 3900.00, 3800.00, '上海仓'),
(14, 9, 'H型钢', '300*300*10*15', 'Q345B', '莱钢', 200.00, 3800.00, 4000.00, 3900.00, '上海仓');
