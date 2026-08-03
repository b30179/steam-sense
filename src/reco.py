# -*- coding: utf-8 -*-
import json, time, logging
logger = logging.getLogger(__name__)

RECO_PROMPT = """你是一个资深游戏博主。基于以下游戏信息和分析数据，写一段推荐语。

要求：适合什么类型的玩家、风格像博主推荐有温度、差评严重可提醒避坑、120字以内、口语化中文。

游戏信息：
名称: {name}  类型: {genres}  简介: {desc}
价格: {price}  好评率: {rating}%
好评点: {praises}  差评点: {complaints}

只返回推荐语文本，不要JSON。"""

def generate_recommendation(config, detail, extraction):
    if not config.is_llm_configured():
        return ''
    from openai import OpenAI
    client = OpenAI(api_key=config.llm_api_key, base_url=config.llm_base_url, timeout=60)
    praises = ', '.join([p['aspect'] for p in extraction.get('praises', [])[:3]])
    complaints = ', '.join([c['aspect'] for c in extraction.get('complaints', [])[:3]])
    prompt = RECO_PROMPT.format(
        name=detail.get('name',''), genres=', '.join(detail.get('genres',[])),
        desc=detail.get('description','')[:200],
        price=detail.get('price_current',''),
        rating=extraction.get('sentiment',{}).get('positive',0),
        praises=praises or '数据不足', complaints=complaints or '数据不足',
    )
    for attempt in range(3):
        try:
            resp = client.chat.completions.create(
                model=config.llm_model, messages=[{'role':'user','content':prompt}],
                temperature=0.8, timeout=60)
            return resp.choices[0].message.content.strip()
        except Exception as e:
            time.sleep(2 ** attempt)
    return ''
