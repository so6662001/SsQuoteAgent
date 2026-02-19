"""NLP询价解析服务 - 使用LLM从自然语言中提取结构化询价信息"""

import json
import logging
from typing import Optional
from openai import AsyncOpenAI
from app.core.config import settings
from app.schemas.quote import InquiryItem, InquiryParseResult

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """你是一个专业的钢铁贸易询价解析助手。你的任务是从用户的自然语言中提取结构化的询价信息。

钢材常见品类包括（但不限于）：
- 螺纹钢（螺纹、抗震螺纹）
- 线材（盘螺、盘圆、高线）
- 热轧卷板（热卷、热轧板卷）
- 冷轧卷板（冷卷、冷轧板卷）
- 中厚板（中板、厚板、开平板）
- 型钢（H型钢、工字钢、槽钢、角钢）
- 管材（无缝管、焊管、方管、镀锌管）
- 带钢（热轧带钢、冷轧带钢）

常见材质：HRB400E、HRB500E、Q235B、Q345B、Q355B、SPHC、SPCC、DC01、SS400等
常见产地/厂家：沙钢、永钢、中天、马钢、鞍钢、宝钢、首钢、河钢、包钢、日照、莱钢等
规格示例：Φ12、Φ16*12m、3.0*1250*C、10*2000*8000、HW200*200等
负差：如"国标负差"、"非标负差"、"过磅"、"理计"等
数量/重量：如"100吨"、"50件"、"200根"等

请将用户输入解析为JSON格式，包含以下字段：
{
  "items": [
    {
      "category": "品类名称（标准化）",
      "spec": "规格",
      "material": "材质",
      "origin": "产地/厂家",
      "tolerance": "负差/单重要求",
      "quantity": 数量(数字),
      "quantity_unit": "单位(吨/根/件/米)"
    }
  ],
  "is_negotiation": false,  // 是否为还价，如"便宜点"、"3500行不行"
  "negotiation_price": null, // 还价价格
  "is_confirmation": false, // 是否为确认下单，如"可以"、"下单"、"就这个价"
  "is_greeting": false,     // 是否为寒暄，如"你好"、"在吗"
  "confidence": 0.9         // 解析置信度 0-1
}

注意事项：
1. 用户可能一次询问多个品种，要分别提取
2. 规格要保持用户原始表述，但做基本标准化（如"12的螺纹" → spec="Φ12"）
3. 未提到的字段设为null
4. 如果用户在还价（提到具体价格或说"便宜点""再让让"等），标记is_negotiation为true
5. 如果用户说"可以""行""下单""就这个价""订了"等，标记is_confirmation为true
6. 如果用户只是打招呼、寒暄，标记is_greeting为true
7. 数量要尽量转换为数字，单位单独标记
8. 同品类同规格应自动合并"""

SUPPLEMENT_PROMPT_TEMPLATE = """用户正在补充钢材询价信息。当前已有信息如下：
{current_info}

用户缺少的字段为：{missing_fields}

请从用户的回复中提取缺少字段的值，以JSON格式返回：
{{
  {field_template}
}}

如果用户回复中无法识别缺少的字段，对应字段设为null。"""


class NLPService:
    def __init__(self):
        self._client = None

    @property
    def client(self) -> AsyncOpenAI:
        if self._client is None:
            self._client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
            )
        return self._client

    async def parse_inquiry(self, text: str, conversation_history: Optional[list[dict]] = None) -> InquiryParseResult:
        """解析用户询价文本"""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        if conversation_history:
            for msg in conversation_history[-6:]:
                messages.append(msg)

        messages.append({"role": "user", "content": text})

        try:
            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                temperature=0.1,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            data = json.loads(content)

            items = []
            for item_data in data.get("items", []):
                items.append(InquiryItem(
                    category=item_data.get("category"),
                    spec=item_data.get("spec"),
                    material=item_data.get("material"),
                    origin=item_data.get("origin"),
                    tolerance=item_data.get("tolerance"),
                    quantity=item_data.get("quantity"),
                    quantity_unit=item_data.get("quantity_unit"),
                ))

            return InquiryParseResult(
                items=items,
                is_negotiation=data.get("is_negotiation", False),
                negotiation_price=data.get("negotiation_price"),
                is_confirmation=data.get("is_confirmation", False),
                is_greeting=data.get("is_greeting", False),
                raw_text=text,
                confidence=data.get("confidence", 0.0),
            )

        except Exception as e:
            logger.error(f"NLP解析失败: {e}")
            return InquiryParseResult(raw_text=text, confidence=0.0)

    async def parse_supplement(
        self,
        text: str,
        current_item: InquiryItem,
        missing_fields: list[str],
    ) -> dict:
        """解析补充信息"""
        current_info = json.dumps(current_item.model_dump(exclude_none=True), ensure_ascii=False)
        field_template = ",\n  ".join([f'"{f}": "提取到的值或null"' for f in missing_fields])

        prompt = SUPPLEMENT_PROMPT_TEMPLATE.format(
            current_info=current_info,
            missing_fields="、".join(missing_fields),
            field_template=field_template,
        )

        try:
            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": text},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )

            content = response.choices[0].message.content
            return json.loads(content)

        except Exception as e:
            logger.error(f"补充信息解析失败: {e}")
            return {}

    async def generate_reply(self, prompt: str, context: str = "") -> str:
        """生成自然语言回复"""
        messages = [
            {
                "role": "system",
                "content": "你是一个专业友好的钢铁贸易销售助手。请用简洁、专业的语言回复客户。" + (f"\n\n上下文：{context}" if context else ""),
            },
            {"role": "user", "content": prompt},
        ]

        try:
            response = await self.client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=messages,
                temperature=0.7,
                max_tokens=500,
            )
            return response.choices[0].message.content
        except Exception as e:
            logger.error(f"生成回复失败: {e}")
            return "抱歉，系统暂时繁忙，请稍后再试。"


nlp_service = NLPService()
