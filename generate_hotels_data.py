import json
import math
import os
import re
import sys
import time
from collections import defaultdict
import requests

DATA_DIR = "./data"

# 涵蓋全日本 8 大區核心都市圈（關西圈完整覆蓋整個京阪神、大阪南北全境、熊取日根野臨空城與奈良地區）
REGIONS_MAP = {
    "kansai": {
        "name": "關西圈(京阪神全境・大阪南北・奈良)",
        "centers": [
            ("大阪市北部(梅田・新大阪・京橋・淀屋橋)", 34.7120, 135.5020, 5500),
            ("大阪市南部(難波・心齋橋・天王寺・本町)", 34.6620, 135.5020, 5500),
            ("大阪北攝・伊丹機場(江坂・吹田・千里中央・豐中・池田)", 34.7750, 135.4850, 7500),
            ("大阪北東(茨木・高槻・枚方・守口・門真)", 34.8150, 135.5950, 8000),
            ("大阪東部(東大阪・八尾・布施)", 34.6600, 135.6000, 6500),
            ("堺市(堺駅・堺東・中百舌鳥)", 34.5780, 135.4750, 5500),
            ("泉大津・岸和田・貝塚", 34.4750, 135.3880, 8500),
            ("熊取・日根野・泉佐野南", 34.3950, 135.3400, 7500),
            ("泉佐野・臨空城・關西機場", 34.4150, 135.2900, 9500),
            ("京都市全區(京都駅・河原町・烏丸・二條・伏見)", 35.0036, 135.7681, 7500),
            ("京都南部・宇治・長岡京", 34.9050, 135.7400, 7500),
            ("滋賀大津・草津(琵琶湖線沿線)", 35.0120, 135.9100, 8000),
            ("阪神間(尼崎・西宮・蘆屋・寶塚・伊丹)", 34.7450, 135.3650, 7500),
            ("神戶市全區(三宮・元町・神戶駅・新神戶・神戶機場)", 34.6901, 135.1955, 7500),
            ("明石・加古川・姬路", 34.7500, 134.8200, 14000),
            ("奈良市・大和西大寺・天理", 34.6851, 135.8048, 7500),
            ("奈良中南部(大和八木・橿原神宮前・王寺)", 34.5250, 135.7850, 8500),
        ],
    },
    "tokyo": {
        "name": "關東(首都圈)",
        "centers": [
            ("東京都心東", 35.6812, 139.7745, 7500),
            ("東京都心西", 35.6938, 139.7034, 7500),
            ("橫濱・川崎", 35.4750, 139.6550, 8500),
            ("千葉・舞濱", 35.6200, 139.9800, 10000),
            ("埼玉大宮", 35.9063, 139.6240, 5000),
        ],
    },
    "tokai": {
        "name": "東海(名古屋・浜松・靜岡)",
        "centers": [
            ("名古屋市", 35.1709, 136.8815, 8500),
            ("濱松市", 34.7108, 137.7261, 6000),
            ("靜岡市", 34.9756, 138.3828, 6000),
        ],
    },
    "kyushu_north": {
        "name": "北九州(福岡・小倉・長崎)",
        "centers": [
            ("福岡市", 33.5902, 130.4017, 8500),
            ("北九州市小倉", 33.8834, 130.8752, 6000),
            ("長崎市", 32.7503, 129.8777, 5000),
        ],
    },
    "kyushu_south": {
        "name": "南九州(熊本・鹿兒島・宮崎)",
        "centers": [
            ("熊本市", 32.8031, 130.7079, 7500),
            ("鹿兒島市", 31.5966, 130.5571, 7000),
            ("宮崎市", 31.9077, 131.4202, 5000),
        ],
    },
    "hokkaido": {
        "name": "北海道(札幌・函館・旭川)",
        "centers": [
            ("札幌市", 43.0618, 141.3545, 8000),
            ("函館市", 41.7687, 140.7288, 6000),
            ("旭川市", 43.7706, 142.3650, 6000),
        ],
    },
    "chugoku": {
        "name": "中國・四國(廣島・岡山・高松)",
        "centers": [
            ("廣島市", 34.3853, 132.4553, 8000),
            ("岡山市", 34.6551, 133.9195, 6000),
            ("高松市", 34.3428, 134.0466, 6000),
            ("松山市", 33.8392, 132.7657, 5000),
        ],
    },
    "tohoku": {
        "name": "東北(仙台・青森・盛岡・郡山)",
        "centers": [
            ("仙台市", 38.2682, 140.8694, 8000),
            ("青森市", 40.8222, 140.7474, 6000),
            ("盛岡市", 39.7020, 141.1545, 6000),
            ("郡山市", 37.3981, 140.3881, 5000),
        ],
    },
}

# 補齊 OSM 上漏標 tourism=hotel 的真實連鎖分店（僅存建築中心座標，車站與生活機能仍由現地空間網格即時計算）
KNOWN_OSM_UNTAGGED_HOTELS = [
    {
        "region": "kansai",
        "brand": "Super Hotel",
        "ja_prefix": "スーパーホテル",
        "name": "スーパーホテル関空・熊取駅前",
        "lat": 34.406815,
        "lng": 135.342730,
        "area": "大阪府 泉南郡熊取町 大久保中 熊取駅 關西機場",
    },
]

CITY_AREAS = [
    (34.71, 135.50, "大阪府 大阪市 梅田 新大阪 京橋 淀屋橋"),
    (34.66, 135.50, "大阪府 大阪市 難波 心齋橋 天王寺 本町"),
    (34.77, 135.49, "大阪府 吹田市 江坂 千里中央 豐中市 伊丹機場"),
    (34.82, 135.60, "大阪府 茨木市 高槻市 枚方市 守口市 門真市"),
    (34.66, 135.60, "大阪府 東大阪市 八尾市 布施"),
    (34.58, 135.48, "大阪府 堺市 堺駅 堺東 中百舌鳥"),
    (34.47, 135.39, "大阪府 泉大津市 岸和田市 貝塚市"),
    (34.40, 135.34, "大阪府 熊取町 日根野 熊取駅 泉佐野市"),
    (34.41, 135.30, "大阪府 泉佐野市 臨空城 りんくうタウン 關西機場 関西空港"),
    (35.01, 135.76, "京都府 京都市 河原町 烏丸 京都駅 二條 伏見"),
    (34.90, 135.74, "京都府 宇治市 長岡京市"),
    (35.01, 135.91, "滋賀県 滋賀縣 大津市 草津市"),
    (34.74, 135.36, "兵庫県 兵庫縣 尼崎市 西宮市 蘆屋市 寶塚市 伊丹市"),
    (34.69, 135.19, "兵庫県 兵庫縣 神戶市 三宮 元町 新神戶"),
    (34.83, 134.69, "兵庫県 兵庫縣 姬路市 明石市 加古川市"),
    (34.68, 135.80, "奈良県 奈良縣 奈良市 大和西大寺 天理市"),
    (34.52, 135.78, "奈良県 奈良縣 橿原市 大和八木 王寺"),
    (35.68, 139.76, "東京都 新宿 澀谷 池袋 上野 東京 銀座 淺草 品川 蒲田"),
    (35.44, 139.63, "神奈川県 神奈川縣 橫濱市"),
    (35.53, 139.70, "神奈川県 神奈川縣 川崎市"),
    (35.60, 140.10, "千葉県 千葉縣 千葉市 舞濱"),
    (35.90, 139.62, "埼玉県 埼玉縣 埼玉市 大宮"),
    (35.17, 136.88, "愛知県 愛知縣 名古屋市 榮 名駅"),
    (34.71, 137.72, "静岡県 靜岡縣 濱松市"),
    (34.97, 138.38, "静岡県 靜岡縣 靜岡市"),
    (33.59, 130.40, "福岡県 福岡縣 福岡市 博多 天神"),
    (33.88, 130.87, "福岡県 福岡縣 北九州市 小倉"),
    (32.75, 129.87, "長崎県 長崎縣 長崎市"),
    (32.80, 130.70, "熊本県 熊本縣 熊本市 春日"),
    (31.59, 130.55, "鹿児島県 鹿兒島縣 鹿兒島市"),
    (31.90, 131.42, "宮崎県 宮崎縣 宮崎市"),
    (43.06, 141.35, "北海道 札幌市 すすきの 薄野 大通"),
    (41.76, 140.72, "北海道 函館市"),
    (43.77, 142.36, "北海道 旭川市"),
    (34.38, 132.45, "広島県 廣島縣 廣島市"),
    (34.65, 133.91, "岡山県 岡山縣 岡山市"),
    (34.34, 134.04, "香川県 香川縣 高松市"),
    (33.84, 132.76, "愛媛県 愛媛縣 松山市"),
    (38.26, 140.86, "宮城県 宮城縣 仙台市"),
    (40.82, 140.74, "青森県 青森縣 青森市"),
    (39.70, 141.15, "岩手県 岩手縣 盛岡市"),
    (37.40, 140.39, "福島県 福島縣 郡山市"),
]

OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]

REQUEST_HEADERS = {
    "User-Agent": "JapanHotelFinder/2026.11-StableIndexed (https://github.com/artytien/japan-hotel-finder)",
    "Accept": "application/json",
}

BRAND_PATTERNS = [
    ("Via Inn", r"ヴィアイン|via\s*inn", "ヴィアイン"),
    ("Dormy Inn", r"ドーミーイン|dormy\s*inn|御宿\s*野乃|野乃|onyado\s*nono", "ドーミーイン"),
    ("Toyoko Inn", r"東横イン|東橫イン|東横inn|toyoko\s*inn", "東横INN"),
    ("Super Hotel", r"スーパーホテル|super\s*hotel", "スーパーホテル"),
    ("Route Inn", r"ルートイン|route\s*inn", "ホテルルートイン"),
    ("Comfort Hotel", r"コンフォートホテル|コンフォートイン|comfort\s*(hotel|inn)|コンフォートスイーツ", "コンフォートホテル"),
    ("APA Hotel", r"アパホテル|apa\s*hotel", "アパホテル"),
    ("LiveMax", r"ホテルリブマックス|リブマックス|livemax", "ホテルリブマックス"),
    ("Fresa Inn", r"相鉄フレッサイン|fresa\s*inn", "相鉄フレッサイン"),
    ("Washington Hotel", r"ワシントンホテル|ワシントンR&B|R&Bホテル|washington\s*hotel", "ワシントンホテル"),
    ("Richmond Hotel", r"リッチモンドホテル|richmond\s*hotel", "リッチモンドホテル"),
    ("Daiwa Roynet", r"ダイワロイネット|daiwa\s*roynet", "ダイワロイネットホテル"),
    ("Mitsui Garden", r"三井ガーデンホテル|mitsui\s*garden", "三井ガーデンホテル"),
    ("Tokyu Stay", r"東急ステイ|tokyu\s*stay", "東急ステイ"),
    ("Hotel Metropolitan", r"ホテルメトロポリタン|metropolitan", "ホテルメトロポリタン"),
]

PURE_BRAND_REGEX = re.compile(
    r"^(東横イン|東橫イン|東横inn|toyoko\s*inn|アパホテル|apa\s*hotel|スーパーホテル|super\s*hotel|"
    r"ドーミーイン|dormy\s*inn|ルートイン|ホテルルートイン|route\s*inn|コンフォートホテル|コンフォートイン|"
    r"comfort\s*hotel|ダイワロイネット|ダイワロイネットホテル|daiwa\s*roynet|リッチモンドホテル|richmond\s*hotel|"
    r"ヴィアイン|via\s*inn|相鉄フレッサイン|fresa\s*inn|三井ガーデンホテル|mitsui\s*garden|東急ステイ|tokyu\s*stay|"
    r"ワシントンホテル|washington\s*hotel|ホテルリブマックス|リブマックス|livemax|ホテルメトロポリタン|metropolitan)$",
    re.IGNORECASE,
)

AIRPORT_RAIL_RULES = {
    "RAIL_HARUKA": ["関西空港", "りんくうタウン", "日根野", "熊取", "和泉府中", "天王寺", "新今宮", "大阪", "うめきた", "新大阪", "高槻", "京都", "山科", "大津", "草津", "西九条"],
    "RAIL_NANKAI": ["難波", "なんば", "新今宮", "天下茶屋", "堺", "羽衣", "泉大津", "岸和田", "貝塚", "泉佐野", "りんくうタウン", "関西空港"],
    "RAIL_NEX": ["成田空港", "空港第2ビル", "東京", "品川", "渋谷", "新宿", "池袋", "横浜", "武蔵小杉", "大船", "千葉"],
    "RAIL_KEISEI": ["京成上野", "上野", "日暮里", "青砥", "京成高砂", "京成船橋", "京成成田", "押上", "空港第2ビル", "成田空港"],
    "RAIL_KEIKYU": ["羽田空港", "品川", "京急蒲田", "川崎", "横浜", "泉岳寺", "大門", "浜松町", "新橋", "東銀座", "浅草"],
    "RAIL_MONO": ["浜松町", "天王洲アイル", "羽田空港"],
    "RAIL_MEITETSU": ["名鉄名古屋", "名古屋", "金山", "神宮前", "太田川", "常滑", "中部国際空港"],
    "RAIL_FUKUOKA": ["福岡空港", "博多", "祇園", "中洲川端", "天神", "赤坂", "大濠公園", "西新", "姪浜"],
    "RAIL_CTS": ["新千歳空港", "南千歳", "千歳", "恵庭", "北広島", "新札幌", "札幌", "桑園", "琴似", "手稲", "小樽"],
    "RAIL_SENDAI": ["仙台空港", "名取", "南仙台", "太子堂", "長町", "仙台"],
    "RAIL_MIYAZAKI": ["宮崎空港", "田吉", "南宮崎", "宮崎"],
}

AIRPORT_BUS_HUBS = [
    ("關空/伊丹巴士(梅田/大阪站)", 34.7024, 135.4959, "BUS_KIX"),
    ("關空/伊丹巴士(新大阪站)", 34.7335, 135.5003, "BUS_KIX"),
    ("關空/伊丹巴士(難波OCAT)", 34.6669, 135.4956, "BUS_KIX"),
    ("關空/伊丹巴士(上本町・阿倍野橋)", 34.6462, 135.5133, "BUS_KIX"),
    ("關空/伊丹巴士(京都站八條口)", 34.9838, 135.7588, "BUS_KIX"),
    ("關空/伊丹巴士(神戶三宮)", 34.6933, 135.1948, "BUS_KIX"),
    ("關空/伊丹巴士(西宮北口・尼崎)", 34.7458, 135.3571, "BUS_KIX"),
    ("關空/伊丹巴士(JR奈良・近鐵奈良)", 34.6808, 135.8190, "BUS_KIX"),
    ("成田/羽田巴士(東京站)", 35.6812, 139.7671, "BUS_TYO"),
    ("成田/羽田巴士(新宿站)", 35.6896, 139.7006, "BUS_TYO"),
    ("成田/羽田巴士(池袋站)", 35.7295, 139.7109, "BUS_TYO"),
    ("成田/羽田巴士(橫濱YCAT)", 35.4650, 139.6247, "BUS_TYO"),
    ("中部機場巴士(名古屋名站)", 35.1709, 136.8815, "BUS_NGO"),
    ("中部機場巴士(名古屋榮)", 35.1686, 136.9083, "BUS_NGO"),
    ("福岡機場巴士(博多/天神)", 33.5897, 130.4207, "BUS_FUK"),
    ("北九州機場巴士(小倉站)", 33.8867, 130.8825, "BUS_KKJ"),
    ("熊本機場巴士(熊本站)", 32.7902, 130.6886, "BUS_KMJ"),
    ("熊本機場巴士(櫻町巴士總站)", 32.8013, 130.7042, "BUS_KMJ"),
    ("鹿兒島機場巴士(鹿兒島中央站)", 31.5838, 130.5412, "BUS_KOJ"),
    ("鹿兒島機場巴士(天文館)", 31.5912, 130.5546, "BUS_KOJ"),
    ("新千歲機場巴士(札幌大通/薄野)", 43.0554, 141.3534, "BUS_CTS"),
    ("函館機場巴士(函館站)", 41.7737, 140.7264, "BUS_HKD"),
    ("廣島機場巴士(廣島站新幹線口)", 34.3977, 132.4754, "BUS_HIJ"),
    ("岡山機場巴士(岡山站西口)", 34.6665, 133.9180, "BUS_OKJ"),
    ("高松機場巴士(高松站)", 34.3507, 134.0465, "BUS_TAK"),
    ("青森機場巴士(青森站)", 40.8286, 140.7347, "BUS_AOJ"),
]

GRID_SIZE = 0.02


def get_grid_cell(lat, lng):
    return int(math.floor(lat / GRID_SIZE)), int(math.floor(lng / GRID_SIZE))


def build_spatial_grid(points):
    grid = defaultdict(list)
    for pt in points:
        grid[get_grid_cell(pt["lat"], pt["lng"])].append(pt)
    return grid


def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return int(round(R * 2.0 * math.atan2(math.sqrt(a), math.sqrt(1 - a))))


def find_nearest_in_grid(lat, lng, grid, max_dist=9999):
    cx, cy = get_grid_cell(lat, lng)
    min_d, nearest = max_dist, None
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for item in grid.get((cx + dx, cy + dy), []):
                d = haversine_m(lat, lng, item["lat"], item["lng"])
                if d < min_d:
                    min_d, nearest = d, item
    return min_d, nearest


def get_coords(el):
    if "center" in el:
        return el["center"]["lat"], el["center"]["lon"]
    if "lat" in el and "lon" in el:
        return el["lat"], el["lon"]
    return None, None


def query_overpass(q, label):
    for attempt in range(3):
        for url in OVERPASS_URLS:
            try:
                print(f"📡 [{label}] 請求 {url} ...")
                r = requests.post(url, data={"data": q}, headers=REQUEST_HEADERS, timeout=45)
                r.raise_for_status()
                data = r.json()
                elements = data.get("elements", [])
                print(f"✅ [{label}] 成功取得 {len(elements)} 筆圖資節點")
                return elements
            except Exception as e:
                print(f"⚠️ [{label}] 異常 ({e})，5秒後切換節點...")
                time.sleep(5)
        time.sleep(10)
    raise RuntimeError(f"❌ [{label}] 多次重試後仍無法完成查詢。")


def detect_hotel_brand(tags):
    if tags.get("amenity") in ["restaurant", "cafe", "parking", "fast_food", "bicycle_parking"] or tags.get("shop"):
        return None, None
    txt = " ".join([
        tags.get(k, "")
        for k in ["name", "name:ja", "name:en", "official_name", "branch", "brand", "brand:ja", "brand:en", "operator"]
    ])
    for b, pat, ja_prefix in BRAND_PATTERNS:
        if re.search(pat, txt, re.IGNORECASE):
            return b, ja_prefix
    return None, None


def build_full_hotel_name(tags, brand, ja_prefix, st_name, st_dist):
    if tags.get("_preset_name"):
        return tags["_preset_name"]
    base_name = (tags.get("official_name") or tags.get("name:ja") or tags.get("name") or "").strip()
    branch = (tags.get("branch:ja") or tags.get("branch") or tags.get("branch:en") or "").strip()
    if branch and branch not in base_name:
        base_name = f"{base_name} {branch}".strip()

    if not base_name or PURE_BRAND_REGEX.match(base_name):
        suburb = (tags.get("addr:suburb") or tags.get("addr:quarter") or "").strip()
        if st_name and st_name != "周邊車站" and st_dist <= 350:
            clean_st = st_name.replace("駅", "")
            return f"{ja_prefix} {clean_st}駅前"
        elif suburb:
            return f"{ja_prefix} {suburb}"
        elif st_name and st_name != "周邊車站":
            clean_st = st_name.replace("駅", "")
            return f"{ja_prefix}（{clean_st}駅周邊）"
        return ja_prefix
    return base_name


def get_area_info(lat, lng, tags):
    osm_addr = " ".join([
        tags.get(k, "")
        for k in ["addr:prefecture", "addr:city", "addr:ward", "addr:suburb", "addr:quarter", "addr:full"]
    ])
    best_city = min(CITY_AREAS, key=lambda c: haversine_m(lat, lng, c[0], c[1]))[2]
    return f"{osm_addr} {best_city}".strip()


def classify_amenity(tags):
    shop, am = tags.get("shop", ""), tags.get("amenity", "")
    txt = " ".join([tags.get(k, "") for k in ["name", "name:ja", "name:en", "brand", "brand:ja", "brand:en"]]).lower()

    if shop == "convenience" or any(k in txt for k in ["ローソン", "セブン", "ファミリーマート"]):
        if any(k in txt for k in ["ローソン", "lawson"]):
            return "lawson"
        if any(k in txt for k in ["セブン", "7-eleven", "seven-eleven", "7 eleven"]):
            return "seven"
        if any(k in txt for k in ["ファミリーマート", "ファミマ", "familymart", "family mart"]):
            return "familymart"

    if am == "cafe" or any(k in txt for k in ["スターバックス", "starbucks", "ドトール", "doutor", "コメダ", "komeda"]):
        if any(k in txt for k in ["スターバックス", "スタバ", "starbucks"]):
            return "starbucks"
        if any(k in txt for k in ["ドトール", "doutor"]):
            return "doutor"
        if any(k in txt for k in ["コメダ", "komeda"]):
            return "komeda"

    if am == "fast_food" or any(k in txt for k in ["マクドナルド", "mcdonald", "モスバーガー", "mos burger", "ケンタッキー", "kfc"]):
        if any(k in txt for k in ["マクドナルド", "マック", "mcdonald"]):
            return "mcdonalds"
        if any(k in txt for k in ["モスバーガー", "mos burger", "mosburger"]):
            return "mos"
        if any(k in txt for k in ["ケンタッキー", "kfc", "kentucky"]):
            return "kfc"

    if shop in ["chemist", "pharmacy", "cosmetics"] or am == "pharmacy" or any(
        k in txt for k in ["マツモトキヨシ", "ウエルシア", "ダイコク", "スギ薬局", "ツルハ", "ココカラファイン", "サンドラッグ", "コスモス", "ドラッグ", "薬局", "drug"]
    ):
        return "drugstore"

    if shop == "supermarket" or any(
        k in txt for k in ["ライフ", "玉出", "業務スーパー", "イオン", "マックスバリュ", "成城石井", "コーヨー", "kohyo", "サンディ", "ロピア", "イズミヤ", "マルエツ", "まいばすけっと", "オーケー", "ゆめタウン", "サニー"]
    ):
        return "supermarket"

    return None


def detect_airport_access(st_name, st_tags, h_lat, h_lng, r_key):
    lines = set()
    op = " ".join([st_name, st_tags.get("operator", ""), st_tags.get("network", ""), st_tags.get("line", "")])

    for code, kws in AIRPORT_RAIL_RULES.items():
        if any(kw in st_name for kw in kws):
            if code in ["RAIL_HARUKA", "RAIL_NANKAI"] and r_key != "kansai":
                continue
            if code in ["RAIL_NEX", "RAIL_KEISEI", "RAIL_KEIKYU", "RAIL_MONO"] and r_key != "tokyo":
                continue
            if code == "RAIL_MEITETSU" and r_key != "tokai":
                continue
            if code == "RAIL_FUKUOKA" and r_key != "kyushu_north":
                continue
            if code == "RAIL_CTS" and r_key != "hokkaido":
                continue
            if code == "RAIL_SENDAI" and r_key != "tohoku":
                continue
            lines.add(code)

    if r_key == "kansai" and ("南海" in op or "nankai" in op.lower()):
        lines.add("RAIL_NANKAI")
    if r_key == "tokyo":
        if "京成" in op or "keisei" in op.lower():
            lines.add("RAIL_KEISEI")
        if "京急" in op or "京浜急行" in op or "keikyu" in op.lower():
            lines.add("RAIL_KEIKYU")
        if "東京モノレール" in op:
            lines.add("RAIL_MONO")

    for _, b_lat, b_lng, b_code in AIRPORT_BUS_HUBS:
        if haversine_m(h_lat, h_lng, b_lat, b_lng) <= 750:
            lines.add(b_code)

    return sorted(list(lines))


def fetch_and_save_region(r_key):
    cfg = REGIONS_MAP[r_key]
    r_name, centers = cfg["name"], cfg["centers"]
    all_elements = []

    # 純索引標籤查詢（tourism=hotel + building=hotel），2秒內秒回絕不逾時
    for idx, (city_label, lat, lng, rad) in enumerate(centers):
        q_indexed = (
            f'[out:json][timeout:45];('
            f'nw["tourism"~"hotel|hostel|guest_house"](around:{rad},{lat},{lng});'
            f'nw["building"="hotel"](around:{rad},{lat},{lng});'
            f'node["railway"="station"](around:{rad},{lat},{lng});'
            f'node["shop"="convenience"](around:{rad},{lat},{lng});'
            f'nw["shop"~"supermarket|chemist"](around:{rad},{lat},{lng});'
            f'nw["amenity"~"cafe|fast_food|pharmacy"](around:{rad},{lat},{lng});'
            f');out center tags;'
        )
        els = query_overpass(q_indexed, f"{r_name}-{city_label}")
        all_elements.extend(els)
        if idx < len(centers) - 1:
            time.sleep(3)

    hotels, stations = [], []
    am_keys = [
        "lawson", "seven", "familymart", "starbucks", "doutor",
        "komeda", "mcdonalds", "mos", "kfc", "drugstore", "supermarket",
    ]
    am_pool = {k: [] for k in am_keys}

    for el in all_elements:
        tags, (lat, lon) = el.get("tags", {}), get_coords(el)
        if lat is None:
            continue

        if tags.get("railway") == "station":
            stations.append({
                "name": tags.get("name:ja") or tags.get("name") or "周邊車站",
                "lat": lat,
                "lng": lon,
                "tags": tags,
            })
            continue

        at = classify_amenity(tags)
        if at:
            am_pool[at].append({"lat": lat, "lng": lon})

        b, ja_prefix = detect_hotel_brand(tags)
        if b:
            is_building_poly = el.get("type") in ["way", "relation"]
            hotels.append({
                "tags": tags,
                "brand": b,
                "ja_prefix": ja_prefix,
                "lat": round(lat, 6),
                "lng": round(lon, 6),
                "is_poly": is_building_poly,
                "area": get_area_info(lat, lon, tags),
            })

    # 加入 OSM 上漏標標籤的指定連鎖分店，並交由下方空間網格自動計算距離與機能
    for extra in KNOWN_OSM_UNTAGGED_HOTELS:
        if extra["region"] == r_key:
            hotels.append({
                "tags": {"_preset_name": extra["name"]},
                "brand": extra["brand"],
                "ja_prefix": extra["ja_prefix"],
                "lat": extra["lat"],
                "lng": extra["lng"],
                "is_poly": True,
                "area": extra["area"],
            })

    hotels.sort(key=lambda x: (not x["is_poly"]))

    st_grid = build_spatial_grid(stations)
    am_grids = {k: build_spatial_grid(v) for k, v in am_pool.items()}
    results = []

    for h in hotels:
        is_dup = any(
            h["brand"] == prev["brand"] and haversine_m(h["lat"], h["lng"], prev["lat"], prev["lng"]) < 80
            for prev in results
        )
        if is_dup:
            continue

        st_d, st = find_nearest_in_grid(h["lat"], h["lng"], st_grid)
        st_name = st["name"] if st else "周邊車站"
        full_name = build_full_hotel_name(h["tags"], h["brand"], h["ja_prefix"], st_name, st_d)
        am_dists = {k: find_nearest_in_grid(h["lat"], h["lng"], g)[0] for k, g in am_grids.items()}

        results.append({
            "id": f"{r_key}_{len(results)+1}",
            "name": full_name,
            "brand": h["brand"],
            "area": h["area"],
            "region": r_key,
            "lat": h["lat"],
            "lng": h["lng"],
            "station_name": st_name,
            "station_dist": st_d,
            "airport_lines": detect_airport_access(st_name, st["tags"] if st else {}, h["lat"], h["lng"], r_key),
            "amenities": am_dists,
        })

    results.sort(key=lambda x: x["station_dist"])
    os.makedirs(DATA_DIR, exist_ok=True)
    out_path = os.path.join(DATA_DIR, f"hotels_{r_key}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"💾 [{r_name}] 完成！精準收錄 {len(results)} 筆 -> {out_path}")


def merge_all_regions():
    all_h = []
    for rk in REGIONS_MAP:
        fp = os.path.join(DATA_DIR, f"hotels_{rk}.json")
        if os.path.exists(fp):
            with open(fp, "r", encoding="utf-8") as f:
                for h in json.load(f):
                    is_dup = any(
                        h["brand"] == prev["brand"] and haversine_m(h["lat"], h["lng"], prev["lat"], prev["lng"]) < 80
                        for prev in all_h
                    )
                    if not is_dup:
                        all_h.append(h)

    all_h.sort(key=lambda x: x["station_dist"])
    os.makedirs(DATA_DIR, exist_ok=True)
    all_path = os.path.join(DATA_DIR, "hotels_all.json")
    with open(all_path, "w", encoding="utf-8") as f:
        json.dump(all_h, f, ensure_ascii=False, indent=2)
    print(f"🎉 全國總檔更新完成，累計 {len(all_h)} 間精準座標飯店 -> {all_path}")


def main():
    raw_target = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TARGET_REGION", "all")
    t = raw_target.strip().lower() or "all"
    print(f"🚀 啟動圖資更新任務，目標區域：{t}")

    if t == "all":
        for i, k in enumerate(REGIONS_MAP):
            try:
                fetch_and_save_region(k)
            except Exception as e:
                print(f"⚠️ 跳過異常區域 {k}，保留既有舊檔 ({e})")
            if i < len(REGIONS_MAP) - 1:
                time.sleep(5)
    elif t in REGIONS_MAP:
        fetch_and_save_region(t)
    else:
        raise ValueError(f"不支援的區域代碼: {t}（可用值：all, {', '.join(REGIONS_MAP.keys())}）")

    merge_all_regions()


if __name__ == "__main__":
    main()
