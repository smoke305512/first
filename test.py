import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import random
from urllib.parse import urljoin
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)

# 模拟浏览器请求头列表（随机切换避免被识别）
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0'
]

# 存储数据的列表
data_list = []

def get_random_headers():
    """生成随机请求头"""
    return {
        'User-Agent': random.choice(USER_AGENTS),
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.8,en-US;q=0.5,en;q=0.3',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Cache-Control': 'max-age=0'
    }

def safe_extract(element, selector, attr=None, default=''):
    """安全提取网页元素内容，避免NoneType错误"""
    try:
        if attr:
            result = element.select_one(selector).get(attr, default)
        else:
            result = element.select_one(selector).text.strip()
        # 清理特殊字符
        return result.replace('\r', '').replace('\n', ' ').replace('\t', ' ')
    except (AttributeError, IndexError):
        return default

def parse_movie_item(item):
    """解析单个电影条目数据"""
    # 提取排名
    ranking = safe_extract(item, 'em', default='')
    
    # 提取电影名称（处理多语言名称）
    title_elements = item.select('span.title')
    titles = []
    for elem in title_elements:
        text = elem.text.strip()
        if text.startswith('/'):
            text = text[1:].strip()  # 去除外文名称前的斜杠
        titles.append(text)
    title = '/'.join(titles) if titles else ''
    
    # 提取导演和主演信息
    info_lines = [line.strip() for line in item.select_one('div.bd p').text.split('\n') if line.strip()]
    director_cast = info_lines[0] if len(info_lines) > 0 else ''
    
    # 提取年份、国家、类型
    year, country, genre = '', '', ''
    if len(info_lines) > 1:
        details = [d.strip() for d in info_lines[1].split('/') if d.strip()]
        if len(details) >= 1:
            year = details[0]
        if len(details) >= 2:
            country = details[1]
        if len(details) >= 3:
            genre = details[2]
    
    # 提取评分和评价人数
    rating = safe_extract(item, 'span.rating_num', default='')
    comment_str = safe_extract(item, 'span.pl', default='')
    comment_num = comment_str.replace('人评价', '').replace('(', '').replace(')', '').strip()
    
    # 提取简介
    quote = safe_extract(item, 'span.inq', default='无简介')
    
    # 提取电影链接
    link = safe_extract(item, 'a', 'href', default='')
    
    return [
        ranking, title, director_cast, year, country, genre, 
        rating, comment_num, quote, link
    ]

def scrape_douban_top250():
    """爬取豆瓣电影Top250数据"""
    base_url = "https://movie.douban.com/top250"
    
    for page in range(10):
        start = page * 25
        url = f"{base_url}?start={start}&filter="
        retry_count = 3  # 重试次数
        
        while retry_count > 0:
            try:
                # 随机延迟，模拟人类浏览行为
                time.sleep(random.uniform(1.5, 3.5))
                
                # 发送请求
                headers = get_random_headers()
                response = requests.get(url, headers=headers, timeout=15)
                response.raise_for_status()  # 抛出HTTP错误
                
                # 明确设置编码（豆瓣使用utf-8）
                response.encoding = 'utf-8'
                
                # 解析网页
                soup = BeautifulSoup(response.text, 'html.parser')
                movie_items = soup.select('div.item')
                
                if not movie_items:
                    logging.warning(f"第{page+1}页未找到电影条目，可能页面结构已变化")
                    break
                
                # 解析并存储数据
                for item in movie_items:
                    movie_data = parse_movie_item(item)
                    data_list.append(movie_data)
                
                logging.info(f"第{page+1}页爬取成功，获取{len(movie_items)}条数据")
                break  # 成功获取数据，退出重试循环
                
            except requests.exceptions.RequestException as e:
                retry_count -= 1
                logging.error(f"第{page+1}页爬取失败（剩余重试次数：{retry_count}）：{str(e)}")
                if retry_count > 0:
                    time.sleep(random.uniform(3, 5))  # 重试前等待更长时间
        
        # 每爬3页随机休息更长时间
        if (page + 1) % 3 == 0:
            sleep_time = random.uniform(5, 8)
            logging.info(f"已爬取{page+1}页，休息{sleep_time:.2f}秒...")
            time.sleep(sleep_time)
    
    # 保存数据到CSV
    if data_list:
        # 去重处理（防止重复爬取）
        unique_data = list({tuple(row) for row in data_list})
        # 按排名排序
        unique_data.sort(key=lambda x: int(x[0]) if x[0].isdigit() else float('inf'))
        
        df = pd.DataFrame(
            unique_data,
            columns=['排名', '电影名称', '导演与主演', '上映年份', '国家/地区', 
                    '类型', '评分', '评价人数', '简介', '电影链接']
        )
        
        # 使用utf-8-sig编码确保中文正常显示
        df.to_csv('douban_top250_movies.csv', index=False, encoding='utf-8-sig')
        logging.info(f"数据处理完成，共获取{len(unique_data)}条有效数据，已保存至douban_top250_movies.csv")
    else:
        logging.warning("未获取到任何有效数据，无法生成CSV文件")

if __name__ == "__main__":
    logging.info("开始爬取豆瓣电影Top250数据...")
    scrape_douban_top250()
    logging.info("爬取任务结束")
