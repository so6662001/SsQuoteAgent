package com.steel.quote.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;

import java.util.List;
import java.util.Map;

/**
 * 品类字段配置：定义每个品类需要哪些字段。
 * 在 application.yml 中配置，示例：
 * steel.category-fields:
 *   categories:
 *     螺纹钢:
 *       required-fields: [category, spec, material, quantity]
 *       optional-fields: [origin, tolerance]
 *     热卷:
 *       required-fields: [category, spec, material, origin, quantity]
 *       optional-fields: [unitWeight]
 */
@Data
@Configuration
@ConfigurationProperties(prefix = "steel.category-fields")
public class CategoryFieldConfig {

    private Map<String, CategoryFieldDef> categories;

    @Data
    public static class CategoryFieldDef {
        private List<String> requiredFields;
        private List<String> optionalFields;
    }

    public CategoryFieldDef getFieldDef(String categoryName) {
        if (categories == null) return null;
        return categories.get(categoryName);
    }

    public List<String> getRequiredFields(String categoryName) {
        CategoryFieldDef def = getFieldDef(categoryName);
        return def != null ? def.getRequiredFields() : List.of("category", "spec", "quantity");
    }
}
