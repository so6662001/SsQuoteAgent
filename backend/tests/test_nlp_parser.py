"""
NLP 询价解析引擎测试
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.nlp_parser import parse_inquiry_with_rules


def test_single_item():
    """测试单品询价解析"""
    result = parse_inquiry_with_rules("螺纹钢Φ20 HRB400E 沙钢 50吨")
    assert len(result.items) == 1
    item = result.items[0]
    assert item.category == "螺纹钢"
    assert "20" in (item.specification or "")
    assert item.material == "HRB400E"
    assert item.origin == "沙钢"
    assert item.weight == 50.0
    print(f"[PASS] 单品解析: {item.category} {item.specification} {item.material} {item.origin} {item.weight}吨")


def test_multi_items():
    """测试多品询价解析"""
    result = parse_inquiry_with_rules("螺纹钢Φ20 HRB400E 50吨，热卷3.0*1500 30吨")
    assert len(result.items) >= 2
    categories = [it.category for it in result.items]
    assert "螺纹钢" in categories
    assert "热轧卷板" in categories
    print(f"[PASS] 多品解析: {[(it.category, it.specification) for it in result.items]}")


def test_material_alias():
    """测试材质别名识别"""
    result = parse_inquiry_with_rules("螺纹钢Φ16 三级 永钢 20吨")
    assert len(result.items) == 1
    assert result.items[0].material == "HRB400E"
    print(f"[PASS] 材质别名: 三级 -> {result.items[0].material}")


def test_quantity_parsing():
    """测试数量解析"""
    result = parse_inquiry_with_rules("角钢50*5 100根")
    assert len(result.items) == 1
    assert result.items[0].quantity == 100
    print(f"[PASS] 数量解析: {result.items[0].quantity}根")


def test_missing_fields():
    """测试缺失字段检测"""
    result = parse_inquiry_with_rules("螺纹钢Φ20")
    assert len(result.items) == 1
    assert not result.is_complete
    assert "item_0" in result.missing_fields
    missing = result.missing_fields["item_0"]
    assert "material" in missing
    assert "quantity_or_weight" in missing
    print(f"[PASS] 缺失字段: {missing}")


def test_h_steel():
    """测试H型钢解析"""
    result = parse_inquiry_with_rules("H型钢200*200*8*12 20吨")
    assert len(result.items) == 1
    assert result.items[0].category == "H型钢"
    print(f"[PASS] H型钢: {result.items[0].specification}")


def test_origin_alias():
    """测试产地别名"""
    result = parse_inquiry_with_rules("螺纹钢Φ25 HRB400E 中天 30吨")
    assert result.items[0].origin == "中天钢铁"
    print(f"[PASS] 产地别名: 中天 -> {result.items[0].origin}")


def test_merge_duplicates():
    """测试同品类合并"""
    result = parse_inquiry_with_rules("螺纹钢Φ20 HRB400E 30吨，再来螺纹钢Φ20 HRB400E 20吨")
    lwg_items = [it for it in result.items if it.category == "螺纹钢" and "20" in (it.specification or "")]
    assert len(lwg_items) == 1
    assert lwg_items[0].weight == 50.0
    print(f"[PASS] 合并重复: 30吨+20吨 = {lwg_items[0].weight}吨")


if __name__ == "__main__":
    test_single_item()
    test_multi_items()
    test_material_alias()
    test_quantity_parsing()
    test_missing_fields()
    test_h_steel()
    test_origin_alias()
    test_merge_duplicates()
    print("\n所有NLP解析测试通过!")
