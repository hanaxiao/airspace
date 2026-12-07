import os, json, time, re, random, requests
from bs4 import BeautifulSoup

# 讀取週數（由 workflow_dispatch 傳入，或自動取最新週）
WEEK = os.environ.get('WEEK', '').strip()
if not WEEK:
    with open('data/index.json', encoding='utf-8') as f:
        idx = json.load(f)
    WEEK = idx['weeks'][0]['key']

print(f'🔍 抓取圖片 → {WEEK}')
path = f'data/{WEEK}.json'

with open(path, encoding='utf-8') as f:
    data = json.load(f)

# 模擬真人瀏覽的 Session
session = requests.Session()
session.headers.update({
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7',
    'Accept-Encoding': 'gzip, deflate, br',
    'Connection': 'keep-alive',
    'Upgrade-Insecure-Requests': '1',
})

# 先訪問首頁取得 cookie
try:
    session.get('https://www.airspaceonline.com/tw/zh-hant/', timeout=20)
    print('✅ 已取得 cookie')
except Exception as e:
    print(f'⚠️ 首頁訪問失敗：{e}，繼續嘗試')

def scrape_one(pid, retries=3):
    url = f'https://www.airspaceonline.com/tw/zh-hant/product/TW{pid}'
    for attempt in range(retries):
        try:
            if attempt > 0:
                wait = random.uniform(5, 12)
                print(f'  重試 {attempt}，等待 {wait:.0f} 秒...')
                time.sleep(wait)
            r = session.get(url, timeout=25)
            soup = BeautifulSoup(r.text, 'html.parser')
            pattern = f'photo/{pid}/'
            seen, imgs = set(), []
            for img in soup.find_all('img'):
                for attr in ('src', 'data-src', 'data-lazy-src', 'data-original'):
                    src = img.get(attr, '')
                    if pattern in src and src not in seen:
                        seen.add(src); imgs.append(src)
            if not imgs:
                for m in re.finditer(
                    r'(https?://[^\s"\'> ]+photo/' + re.escape(pid) + r'/[^\s"\'> ]+\.(?:jpg|jpeg|png|webp))',
                    r.text, re.IGNORECASE
                ):
                    src = m.group(1)
                    if src not in seen:
                        seen.add(src); imgs.append(src)
            return imgs[1] if len(imgs) > 1 else (imgs[0] if imgs else None)
        except Exception as e:
            if attempt == retries - 1:
                print(f'  ❌ 重試 {retries} 次仍失敗：{e}')
                return None
    return None

changed = False
for i, (brand, prods) in enumerate(data['products'].items()):
    for j, p in enumerate(prods):
        if p.get('image_url'):
            continue
        pid = p['product_id']
        chosen = scrape_one(pid)
        if chosen:
            p['image_url'] = chosen
            changed = True
            print(f'  ✅ {pid}')
        else:
            print(f'  ⚠️ {pid}：官網無圖')
        # 每 5 款暫停久一點
        count = sum(1 for b in data['products'].values() for x in b if not x.get('image_url'))
        if (j + 1) % 5 == 0:
            wait = random.uniform(4, 8)
            print(f'  ⏸ 暫停 {wait:.0f} 秒...')
            time.sleep(wait)
        else:
            time.sleep(random.uniform(1.5, 3.0))

if changed:
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f'✅ 已更新 {path}')
else:
    print('無需更新')
