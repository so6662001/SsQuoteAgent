package com.steel.quote.repository;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.steel.quote.model.entity.QuoteOrder;
import org.apache.ibatis.annotations.Mapper;

@Mapper
public interface QuoteOrderMapper extends BaseMapper<QuoteOrder> {
}
