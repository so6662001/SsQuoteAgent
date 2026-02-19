package com.steel.quote.repository;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.steel.quote.model.entity.QuoteItem;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

import java.util.List;

@Mapper
public interface QuoteItemMapper extends BaseMapper<QuoteItem> {

    @Select("SELECT * FROM t_quote_item WHERE quote_order_id = #{quoteOrderId} AND deleted = 0")
    List<QuoteItem> selectByQuoteOrderId(Long quoteOrderId);
}
