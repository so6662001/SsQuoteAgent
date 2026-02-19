"""
NLP 询价解析引擎
支持两种模式：
1. LLM模式 - 使用大语言模型解析（准确度高）
2. 规则模式 - 使用正则+关键词解析（离线可用）
"""
import re
import json
from typing import List, Dict, Optional, Tuple
from loguru import logger

from app.schemas.schemas import InquiryItem, InquiryParseResult
from app.core.config import settings


# ============ 常用材质映射 ============
MATERIAL_ALIASES = {
    "三级": "HRB400E", "hrb400": "HRB400E", "hrb400e": "HRB400E",
    "四级": "HRB500E", "hrb500": "HRB500E", "hrb500e": "HRB500E",
    "q235": "Q235B", "q235b": "Q235B", "碳钢": "Q235B",
    "q345": "Q345B", "q345b": "Q345B", "低合金": "Q345B",
    "q355": "Q355B", "q355b": "Q355B",
    "45号钢": "45#", "45钢": "45#",
    "20号钢": "20#", "20钢": "20#",
    "304": "304", "316": "316L", "不锈钢": "304",
}

# 常用产地/厂家
ORIGIN_ALIASES = {
    "沙钢": "沙钢", "永钢": "永钢", "中天": "中天钢铁",
    "马钢": "马钢", "日照": "日照钢铁", "莱钢": "莱钢",
    "济钢": "济钢", "鞍钢": "鞍钢", "本钢": "本钢",
    "宝钢": "宝钢", "武钢": "武钢", "首钢": "首钢",
    "包钢": "包钢", "河钢": "河钢", "柳钢": "柳钢",
    "新钢": "新钢", "萍钢": "萍钢", "南钢": "南钢",
    "兴澄": "兴澄特钢", "西城": "西城钢铁", "长达": "长达钢铁",
}

# 品类关键词
CATEGORY_KEYWORDS = {
    "螺纹钢": ["螺纹钢", "螺纹", "螺纹钢筋", "三级螺纹", "抗震螺纹", "盘螺除外"],
    "盘螺": ["盘螺", "盘条螺纹"],
    "热轧卷板": ["热卷", "热轧卷", "热轧卷板", "热轧板卷", "热板"],
    "冷轧卷板": ["冷卷", "冷轧卷", "冷轧卷板", "冷轧板卷", "冷板"],
    "中厚板": ["中厚板", "中板", "厚板", "普板", "锰板", "开平板"],
    "H型钢": ["h型钢", "h钢", "工字钢", "H型钢", "H钢"],
    "角钢": ["角钢", "角铁", "等边角钢", "不等边角钢"],
    "槽钢": ["槽钢", "槽铁"],
    "圆钢": ["圆钢", "棒材", "圆棒"],
    "无缝管": ["无缝管", "无缝钢管"],
    "镀锌管": ["镀锌管", "镀锌钢管", "白管"],
    "方管": ["方管", "方矩管", "矩管", "矩形管"],
}


async def parse_inquiry_with_llm(text: str) -> InquiryParseResult:
    """使用LLM解析询价文本"""
    if not settings.LLM_API_KEY:
        logger.warning("LLM API Key未配置，回退到规则解析模式")
        return parse_inquiry_with_rules(text)

    try:
        import httpx
        prompt = _build_llm_prompt(text)

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.LLM_API_BASE}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.LLM_MODEL,
                    "messages": [
                        {"role": "system", "content": _get_system_prompt()},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.1,
                    "response_format": {"type": "json_object"},
                },
            )
            result = response.json()
            content = result["choices"][0]["message"]["content"]
            parsed = json.loads(content)

            items = []
            for item_data in parsed.get("items", []):
                items.append(InquiryItem(**item_data))

            return InquiryParseResult(
                items=items,
                raw_text=text,
                confidence=parsed.get("confidence", 0.8),
                is_complete=parsed.get("is_complete", False),
                missing_fields=parsed.get("missing_fields", {}),
            )
    except Exception as e:
        logger.error(f"LLM解析失败: {e}, 回退到规则解析")
        return parse_inquiry_with_rules(text)


def parse_inquiry_with_rules(text: str) -> InquiryParseResult:
    """基于规则的询价文本解析"""
    text = text.strip()
    items = []

    segments = _split_into_segments(text)

    for segment in segments:
        item = _parse_single_segment(segment)
        if item and item.category:
            items.append(item)

    if not items:
        item = _parse_single_segment(text)
        if item and item.category:
            items.append(item)

    items = _merge_duplicate_items(items)

    missing_fields = {}
    all_complete = True
    for i, item in enumerate(items):
        key = f"item_{i}"
        missing = _check_missing_fields(item)
        if missing:
            missing_fields[key] = missing
            all_complete = False

    return InquiryParseResult(
        items=items,
        raw_text=text,
        confidence=0.6 if items else 0.0,
        is_complete=all_complete and len(items) > 0,
        missing_fields=missing_fields,
    )


def _split_into_segments(text: str) -> List[str]:
    """将询价文本拆分成多个商品段落"""
    separators = [r'[,，;；\n]', r'(?:还要|另外|再来|加上|以及|和|还有)']

    for sep in separators:
        parts = re.split(sep, text)
        if len(parts) > 1:
            return [p.strip() for p in parts if p.strip()]

    return [text]


def _parse_single_segment(text: str) -> Optional[InquiryItem]:
    """解析单个询价文本段"""
    text_lower = text.lower()
    item = InquiryItem()

    # 1. 识别品类
    item.category = _extract_category(text_lower)

    # 2. 识别规格
    item.specification = _extract_specification(text, item.category)

    # 3. 识别材质
    item.material = _extract_material(text_lower)

    # 4. 识别产地
    item.origin = _extract_origin(text)

    # 5. 识别数量/重量
    qty, weight = _extract_quantity_weight(text)
    item.quantity = qty
    item.weight = weight

    # 6. 识别负差
    item.tolerance = _extract_tolerance(text)

    # 7. 识别单重
    item.unit_weight = _extract_unit_weight(text)

    return item


def _extract_category(text: str) -> Optional[str]:
    for category, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in text:
                return category
    return None


def _extract_specification(text: str, category: Optional[str]) -> Optional[str]:
    patterns = [
        # Φ + 数字
        r'[φΦ]\s*(\d+(?:\.\d+)?)',
        # 数字*数字*数字
        r'(\d+(?:\.\d+)?\s*[*×xX]\s*\d+(?:\.\d+)?(?:\s*[*×xX]\s*\d+(?:\.\d+)?)?)',
        # DN + 数字
        r'(DN\s*\d+)',
        # 数字#
        r'(\d+\s*#)',
        # 纯直径数字（紧跟在品类关键词后）
        r'(?:螺纹钢?|盘螺|圆钢)\s*(\d{1,2}(?:\.\d)?)\s*(?:的|mm)?',
    ]

    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            spec = match.group(1) if match.lastindex else match.group(0)
            spec = spec.strip()
            if re.match(r'^\d{1,2}(?:\.\d)?$', spec) and category in ["螺纹钢", "盘螺", "圆钢"]:
                spec = f"Φ{spec}"
            return spec

    return None


def _extract_material(text: str) -> Optional[str]:
    for alias, standard in MATERIAL_ALIASES.items():
        if alias in text:
            return standard

    pattern = r'(HRB\d{3}E?|Q\d{3}[A-D]?|[0-9]{2}[#＃]|[0-9]{3}[A-Z]?)'
    match = re.search(pattern, text, re.IGNORECASE)
    if match:
        return match.group(1).upper()

    return None


def _extract_origin(text: str) -> Optional[str]:
    for alias, standard in ORIGIN_ALIASES.items():
        if alias in text:
            return standard
    return None


def _extract_quantity_weight(text: str) -> Tuple[Optional[float], Optional[float]]:
    quantity = None
    weight = None

    weight_patterns = [
        r'(\d+(?:\.\d+)?)\s*[吨t]',
        r'(\d+(?:\.\d+)?)\s*(?:个|吨)',
    ]
    for pattern in weight_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            weight = float(match.group(1))
            break

    qty_patterns = [
        r'(\d+(?:\.\d+)?)\s*(?:根|支|件|张|卷|捆|包|车)',
        r'(?:要|买|来|订|购)\s*(\d+(?:\.\d+)?)\s*(?:根|支|件|张|卷)',
    ]
    for pattern in qty_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            quantity = float(match.group(1))
            break

    return quantity, weight


def _extract_tolerance(text: str) -> Optional[str]:
    tolerance_keywords = {
        "国标": "国标负差", "国标负差": "国标负差",
        "理计": "理论计重", "理论": "理论计重",
        "过磅": "过磅", "实际": "过磅",
        "非标": "非标负差",
    }
    for kw, val in tolerance_keywords.items():
        if kw in text:
            return val
    return None


def _extract_unit_weight(text: str) -> Optional[float]:
    patterns = [
        r'单重\s*[：:约]?\s*(\d+(?:\.\d+)?)\s*(?:kg|公斤|千克)?',
        r'(\d+(?:\.\d+)?)\s*(?:kg|公斤)\s*/?\s*(?:根|支|件)',
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return float(match.group(1))
    return None


def _check_missing_fields(item: InquiryItem) -> List[str]:
    """根据品类检查缺失的必填字段"""
    if not item.category:
        return ["category"]

    category_required = {
        "螺纹钢": ["specification", "material", "quantity_or_weight"],
        "盘螺": ["specification", "material", "quantity_or_weight"],
        "热轧卷板": ["specification", "quantity_or_weight"],
        "冷轧卷板": ["specification", "quantity_or_weight"],
        "中厚板": ["specification", "material", "quantity_or_weight"],
        "H型钢": ["specification", "quantity_or_weight"],
        "角钢": ["specification", "quantity_or_weight"],
        "槽钢": ["specification", "quantity_or_weight"],
        "圆钢": ["specification", "material", "quantity_or_weight"],
        "无缝管": ["specification", "material", "quantity_or_weight"],
        "镀锌管": ["specification", "quantity_or_weight"],
        "方管": ["specification", "quantity_or_weight"],
    }

    required = category_required.get(item.category, ["specification", "quantity_or_weight"])
    missing = []

    for field in required:
        if field == "quantity_or_weight":
            if not item.quantity and not item.weight:
                missing.append("quantity_or_weight")
        elif not getattr(item, field, None):
            missing.append(field)

    return missing


def _merge_duplicate_items(items: List[InquiryItem]) -> List[InquiryItem]:
    """合并同品类同规格的询价项"""
    merged = {}
    for item in items:
        key = (item.category, item.specification, item.material)
        if key in merged:
            existing = merged[key]
            if item.quantity and existing.quantity:
                existing.quantity += item.quantity
            elif item.quantity:
                existing.quantity = item.quantity
            if item.weight and existing.weight:
                existing.weight += item.weight
            elif item.weight:
                existing.weight = item.weight
            if item.origin and not existing.origin:
                existing.origin = item.origin
            if item.tolerance and not existing.tolerance:
                existing.tolerance = item.tolerance
        else:
            merged[key] = item

    return list(merged.values())


def _get_system_prompt() -> str:
    return """你是一个钢铁贸易询价解析助手。你的任务是从用户的询价文本中提取结构化的商品信息。

你需要识别以下字段：
- category: 品类（螺纹钢、盘螺、热轧卷板、冷轧卷板、中厚板、H型钢、角钢、槽钢、圆钢、无缝管、镀锌管、方管）
- specification: 规格
- material: 材质（如HRB400E、Q235B、Q345B等）
- origin: 产地/厂家
- tolerance: 负差要求
- unit_weight: 单重(kg)
- quantity: 数量(根/件/卷等)
- weight: 重量(吨)

不同品类的必填字段不同：
- 螺纹钢/盘螺/圆钢/无缝管/中厚板：需要规格、材质、数量或重量
- 热轧卷板/冷轧卷板/H型钢/角钢/槽钢/镀锌管/方管：需要规格、数量或重量

请以JSON格式返回，格式如下：
{
  "items": [
    {
      "category": "品类名",
      "specification": "规格",
      "material": "材质或null",
      "origin": "产地或null",
      "tolerance": "负差或null",
      "unit_weight": 数字或null,
      "quantity": 数字或null,
      "weight": 数字或null
    }
  ],
  "confidence": 0.0-1.0,
  "is_complete": true/false,
  "missing_fields": {"item_0": ["缺失字段名"]}
}

重要规则：
1. 如果用户提到多种商品，每种作为一个item
2. 同品类同规格的商品要自动合并
3. "三级"=HRB400E，"四级"=HRB500E
4. 注意区分数量(根/件)和重量(吨)
5. 如果某个字段信息不全，对应值设为null"""


def _build_llm_prompt(text: str) -> str:
    return f"请解析以下钢铁询价信息：\n\n{text}"
