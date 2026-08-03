# -*- coding: utf-8 -*-
import requests, logging
from src.config import Config
logger = logging.getLogger(__name__)

class SteamBrowserAPI:
    def __init__(self):
        self._session = None
        cfg = Config()
        self._cookie = cfg.steam_cookie
        self._sid = cfg.steam_session_id

    def _ensure_session(self):
        if self._session is not None:
            return
        self._session = requests.Session()
        self._session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Referer': 'https://store.steampowered.com/',
        })
        self._session.proxies = {'https': 'http://127.0.0.1:7890'}
        if self._cookie:
            self._session.cookies.set('steamLoginSecure', self._cookie, domain='store.steampowered.com')
        if self._sid:
            self._session.cookies.set('sessionid', self._sid, domain='store.steampowered.com')

    def get_reviews(self, appid, count=50):
        self._ensure_session()
        if not self._cookie:
            logger.warning('No cookie set in .env')
            return []
        url = f'https://store.steampowered.com/appreviews/{appid}'
        cursor, reviews = '*', []
        while len(reviews) < count:
            params = {'json':'1','language':'schinese','review_type':'all','num_per_page':min(count,100),'cursor':cursor,'filter':'recent','purchase_type':'all'}
            try:
                resp = self._session.get(url, params=params, timeout=30)
                if resp.status_code != 200:
                    logger.warning(f'API {resp.status_code}')
                    break
                data = resp.json()
                batch = data.get('reviews',[])
                if not batch: break
                for r in batch:
                    reviews.append({'text':r.get('review',''),'voted_up':r.get('voted_up',True),'timestamp':r.get('timestamp_created',0)})
                cursor = data.get('cursor','')
                if not cursor: break
            except Exception as e:
                logger.error(f'Fail: {e}')
                break
        logger.info(f'Reviews: {len(reviews)}')
        return reviews[:count]
