# parser.py - RSS 수집, 다중 고화질 이미지 + 캡션 추출, Gemini 기사 생성 전용 모듈
import os
import re
import gzip
import zlib
import struct
import time
import urllib.request
from urllib.parse import urljoin, urlparse, parse_qs
import xml.etree.ElementTree as ET
from bs4 import BeautifulSoup
from google import genai
import config

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
DEFAULT_BROWSER_HEADERS = {
    "User-Agent": USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/rss+xml;q=0.8,*/*;q=0.7",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
    "Cache-Control": "no-cache",
    "Upgrade-Insecure-Requests": "1",
}
BLOCKED_IMG_KEYWORDS = [
    "logo", "icon", "banner", "btn", "favicon", "avatar", "ad_", "ads/",
    "advert", "adsense", "doubleclick", "googlesyndication", "sponsor", "promo",
    "blank", "placeholder", "spinner", "loading", "1x1", "pixel", "tracking",
    "analytics", "sprite", "sns", "share", "button", "badge", "author", "profile",
    "noimage", "no-image", "default", "reporter", "journalist", "brand",
    "emblem", "ci_", "bi_", "thumb_s", "watermark", "play-button", "widget",
    "/skin/", "/common/", "/layout/", "/assets/vs/",
    "facebook", "twitter", "instagram", "youtube_thumb", "kakao", "naver"
]


def normalize_img_url(base_url, src):
    if not src:
        return ""
    src = src.strip()
    if src.startswith("data:") or src.startswith("blob:"):
        return ""
    if src.startswith("//"):
        return "https:" + src
    if not src.startswith("http"):
        return urljoin(base_url, src)
    return src


def clean_caption_text(raw_caption):
    """이미지 alt/figcaption에서 파일명이나 의미 없는 기호 제거 후 정제"""
    if not raw_caption:
        return ""
    text = re.sub(r"\s+", " ", raw_caption).strip()
    # 파일명 형태(예: 20261115_1234.jpg, image1.png) 제외
    if re.search(r"\.(jpg|jpeg|png|webp|gif)$", text, re.I):
        return ""
    # 너무 짧거나 단순한 단어 제외
    if len(text) < 4 or text.lower() in ("image", "photo", "picture", "이미지", "사진", "썸네일"):
        return ""
    # 불필요한 대괄호 출처 표기([사진=현대차] 등)는 가독성을 위해 정리
    text = re.sub(r"^\[[^\]]+\]\s*", "", text).strip()
    if len(text) > 70:
        text = text[:67].rstrip() + "..."
    return text


def extract_caption_from_tag(img_tag):
    """<img> 태그의 부모 <figure>/<figcaption> 또는 alt/title 속성에서 설명 추출"""
    if not img_tag:
        return ""

    # 1순위: 감싸고 있는 <figure> 내부의 <figcaption> 텍스트
    figure = img_tag.find_parent("figure")
    if figure:
        figcap = figure.find("figcaption")
        if figcap:
            cleaned = clean_caption_text(figcap.get_text())
            if cleaned:
                return cleaned

    # 2순위: ND소프트(모터그래프/카가이/오토헤럴드) 이미지 캡션 클래스 탐색
    parent_box = img_tag.find_parent(["div", "td", "p"])
    if parent_box:
        cap_el = parent_box.find(["figcaption", "span", "p", "div"], class_=re.compile(r"caption|desc|txt|title", re.I))
        if cap_el and cap_el != img_tag:
            cleaned = clean_caption_text(cap_el.get_text())
            if cleaned:
                return cleaned

    # 3순위: img 태그의 alt 또는 title 속성
    alt_text = img_tag.get("alt") or img_tag.get("title") or ""
    return clean_caption_text(alt_text)


def extract_best_from_srcset(srcset_val):
    if not srcset_val:
        return ""
    candidates = [c.strip() for c in re.split(r",\s*(?=https?://|/)", srcset_val) if c.strip()]
    if not candidates:
        return ""
    return candidates[-1].split()[0]


def get_img_fingerprint(img_url):
    parsed = urlparse(img_url)
    path = parsed.path

    # Motor1 / InsideEVs CDN 동일 이미지 ID 통합 (s1/s2/s3 사이즈 변형 중복 제거)
    mgl_match = re.search(r"/images/mgl/([a-zA-Z0-9]+)/", path)
    if mgl_match:
        return f"mgl_{mgl_match.group(1).lower()}"

    fname = os.path.basename(path).lower()
    # 확장자 제거 (.jpg / .webp 동일 사진 중복 방지)
    stem = re.sub(r"\.(jpe?g|png|webp|avif|jfif)$", "", fname)
    # Carscoops 등 선행 사이즈 프리픽스 제거 (l-intro-123 -> intro-123)
    stem = re.sub(r"^(?:xl|l|m|s|thumb|small|medium|large)-", "", stem)
    # 후행 해상도/사이즈 접미사 제거
    stem = re.sub(r"[-_]\d+x\d+$", "", stem)
    stem = re.sub(r"[-_](?:thumb|small|medium|large|scaled|s|m|l)$", "", stem)

    qs = parse_qs(parsed.query)
    id_part = ""
    for key in ("id", "img", "file", "idx", "photo"):
        if key in qs and qs[key]:
            id_part = f"_{key}={qs[key][0]}"
            break

    return f"{stem}{id_part}" if stem else img_url


def is_valid_large_image(img_url, min_width=450, min_height=220):
    try:
        img_headers = {
            **DEFAULT_BROWSER_HEADERS,
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            "Range": "bytes=0-32768",
        }
        req = urllib.request.Request(img_url, headers=img_headers)
        with urllib.request.urlopen(req, timeout=15) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if ctype and not ctype.startswith("image/") and "octet-stream" not in ctype:
                return False
            data = resp.read(32768)

        def check_dims(w, h):
            if w < min_width or h < min_height:
                return False
            ratio = w / max(1, h)
            # 광고 띠배너(너무 납작)나 세로 띠배너 제외
            return 0.45 <= ratio <= 3.6

        if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
            w, h = struct.unpack(">II", data[16:24])
            return check_dims(w, h)

        if data[:2] == b"\xff\xd8":
            idx = 2
            while idx < len(data) - 9:
                if data[idx] != 0xFF:
                    idx += 1
                    continue
                marker = data[idx + 1]
                if marker in (0xC0, 0xC1, 0xC2):
                    h, w = struct.unpack(">HH", data[idx + 5:idx + 9])
                    return check_dims(w, h)
                if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                    idx += 2
                    continue
                seg_len = struct.unpack(">H", data[idx + 2:idx + 4])[0]
                if seg_len < 2:
                    break
                idx += 2 + seg_len

        if data[:4] == b"RIFF" and data[8:12] == b"WEBP" and len(data) >= 30:
            chunk = data[12:16]
            if chunk == b"VP8X" and len(data) >= 30:
                w = int.from_bytes(data[24:27], "little") + 1
                h = int.from_bytes(data[27:30], "little") + 1
                return check_dims(w, h)
            if chunk == b"VP8 " and len(data) >= 30 and data[23:26] == b"\x9d\x01\x2a":
                raw_w, raw_h = struct.unpack("<HH", data[26:30])
                return check_dims(raw_w & 0x3FFF, raw_h & 0x3FFF)
            if chunk == b"VP8L" and len(data) >= 25 and data[20] == 0x2F:
                bits = int.from_bytes(data[21:25], "little")
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
                return check_dims(w, h)

        return len(data) >= 15360
    except Exception:
        return False


def decode_html_bytes(raw_bytes):
    for enc in ("utf-8", "cp949", "euc-kr"):
        try:
            return raw_bytes.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="ignore")


def fetch_url_bytes(url, headers=None, timeout=15, max_retries=2):
    req_headers = {**DEFAULT_BROWSER_HEADERS, **(headers or {})}
    last_err = None
    for attempt in range(max_retries + 1):
        try:
            req = urllib.request.Request(url, headers=req_headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if "gzip" in enc or raw[:2] == b"\x1f\x8b":
                    try:
                        return gzip.decompress(raw)
                    except Exception:
                        return raw
                if "deflate" in enc:
                    try:
                        return zlib.decompress(raw)
                    except Exception:
                        return raw
                return raw
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                wait_sec = 2 * (attempt + 1)
                print(f"HTTP 요청 재시도 ({attempt + 1}/{max_retries}, {wait_sec}s 대기): {url} -> {e}")
                time.sleep(wait_sec)
    raise last_err


def _extract_entry_link(entry):
    # RSS 2.0 <link> / <guid> 및 Atom <link href="..."> 모두 지원
    for child in entry:
        tag = child.tag.split("}")[-1].lower()
        if tag == "link":
            href = (child.attrib.get("href") or "").strip()
            txt = (child.text or "").strip()
            if txt.startswith("http"):
                return txt
            if href.startswith("http"):
                return href
    for child in entry:
        tag = child.tag.split("}")[-1].lower()
        if tag == "guid" and child.text and child.text.strip().startswith("http"):
            return child.text.strip()
    return ""


def _extract_entry_text(entry, names):
    for child in entry:
        tag = child.tag.split("}")[-1].lower()
        if tag in names and child.text and child.text.strip():
            return child.text.strip()
    return ""


def _extract_entry_image(entry, desc_html):
    for child in entry:
        tag = child.tag.split("}")[-1].lower()
        if tag in ("enclosure", "content", "thumbnail"):
            u = (child.attrib.get("url") or "").strip()
            if u.startswith("http"):
                return u
    if desc_html:
        d_soup = BeautifulSoup(desc_html, "html.parser")
        img_tag = d_soup.find("img")
        if img_tag and img_tag.get("src"):
            return img_tag["src"].strip()
    return ""


def fetch_feed_items(feed_conf, history_set, return_stats=False):
    items = []
    target = feed_conf["target_count"]
    candidate_urls = [feed_conf["url"]] + list(feed_conf.get("backup_urls") or [])
    stats = {
        "source": feed_conf["name"],
        "category": feed_conf["category"],
        "used_url": "",
        "raw_entries": 0,
        "skipped_duplicate": 0,
        "skipped_no_link": 0,
        "collected": 0,
        "errors": [],
    }
    print(f"\n[{feed_conf['name']}] RSS 수집 시작 ({feed_conf['category']} - 후보 목표: {target}건)")

    for url_idx, feed_url in enumerate(candidate_urls):
        if url_idx > 0:
            print(f"[{feed_conf['name']}] 백업 RSS URL 시도 ({url_idx}/{len(candidate_urls) - 1}): {feed_url}")
        try:
            raw_data = fetch_url_bytes(feed_url, timeout=15, max_retries=2)
            xml_text = decode_html_bytes(raw_data)

            root = ET.fromstring(xml_text)
            entries = root.findall(".//item")
            if not entries:
                entries = [el for el in root.iter() if el.tag.split("}")[-1].lower() == "entry"]

            stats["raw_entries"] = len(entries)
            stats["used_url"] = feed_url
            seen_in_feed = set()

            for entry in entries:
                if len(items) >= target:
                    break
                link = _extract_entry_link(entry)
                if not link:
                    stats["skipped_no_link"] += 1
                    continue
                if link in history_set or link in seen_in_feed:
                    stats["skipped_duplicate"] += 1
                    continue
                seen_in_feed.add(link)

                title = _extract_entry_text(entry, ("title",))
                desc = _extract_entry_text(entry, ("description", "summary", "content"))
                feed_img = _extract_entry_image(entry, desc)

                items.append({
                    "source": feed_conf["name"],
                    "category": feed_conf["category"],
                    "title": title,
                    "link": link,
                    "feed_img": feed_img,
                    "feed_desc": desc
                })

            stats["collected"] = len(items)
            print(
                f"[{feed_conf['name']}] RSS 파싱 완료: 원본 {stats['raw_entries']}건 | "
                f"중복 제외 {stats['skipped_duplicate']}건 | 링크누락 {stats['skipped_no_link']}건 | "
                f"신규 후보 {stats['collected']}건"
            )
            if items:
                break
            else:
                stats["errors"].append(f"신규 미발행 기사 0건 ({feed_url})")
        except Exception as e:
            err_msg = f"{type(e).__name__}: {e}"
            stats["errors"].append(f"{feed_url} -> {err_msg}")
            print(f"[{feed_conf['name']}] RSS 수집 오류 ({feed_url}): {err_msg}")

    if return_stats:
        return items, stats
    return items


CAR_BRAND_MODEL_GROUPS = [
    ("hyundai", ("현대", "현대차", "hyundai", "아이오닉", "ioniq", "그랜저", "grandeur", "싼타페", "santafe", "아반떼", "elantra", "쏘나타", "sonata", "팰리세이드", "palisade", "투싼", "tucson", "코나", "kona", "캐스퍼", "casper")),
    ("kia", ("기아", "kia", "쏘렌토", "sorento", "카니발", "carnival", "스포티지", "sportage", "셀토스", "seltos", "k8", "k5", "k9", "ev3", "ev6", "ev9", "타스만", "tasman")),
    ("genesis", ("제네시스", "genesis", "gv60", "gv70", "gv80", "gv90", "g70", "g80", "g90")),
    ("tesla", ("테슬라", "tesla", "사이버캡", "cybercab", "사이버트럭", "cybertruck", "모델y", "model-y", "model y", "모델3", "model-3", "model 3", "모델s", "모델x")),
    ("bmw", ("bmw", "비엠더블유", "5시리즈", "3시리즈", "7시리즈", "x5", "x3", "x7", "ix")),
    ("mercedes", ("벤츠", "메르세데스", "mercedes", "benz", "e클래스", "s클래스", "c클래스", "glc", "gle", "gls", "amg")),
    ("audi", ("아우디", "audi", "q4", "q6", "q7", "q8", "sq9", "a6", "e-tron", "이트론")),
    ("porsche", ("포르쉐", "porsche", "911", "gt3", "박스터", "boxster", "카이엔", "cayenne", "타이칸", "taycan", "마칸", "macan", "파나메라", "panamera")),
    ("toyota", ("토요타", "도요타", "toyota", "랜드크루저", "land-cruiser", "land cruiser", "캠리", "camry", "라브4", "rav4", "프리우스", "prius", "수프라", "supra")),
    ("lexus", ("렉서스", "lexus", "es300", "rx", "nx", "lx")),
    ("subaru", ("스바루", "subaru", "크로스트렉", "crosstrek", "레보그", "levorg", "wrx", "brz", "포레스터", "forester")),
    ("nissan", ("닛산", "nissan", "프론티어", "frontier", "gt-r", "gtr", "알티마", "로그", "패스파인더")),
    ("ford", ("포드", "ford", "머스탱", "mustang", "브롱코", "bronco", "익스플로러", "explorer", "f-150")),
    ("chevrolet", ("쉐보레", "chevrolet", "chevy", "콜벳", "corvette", "카마로", "트랙스", "트레일블레이저")),
    ("volvo", ("볼보", "volvo", "xc40", "xc60", "xc90", "ex30", "ex90")),
    ("volkswagen", ("폭스바겐", "volkswagen", "골프", "티구안", "tiguan", "id.4", "투아렉")),
    ("honda", ("혼다", "honda", "시빅", "civic", "어코드", "accord", "cr-v", "프렐류드", "prelude")),
    ("ferrari", ("페라리", "ferrari")),
    ("lamborghini", ("람보르기니", "lamborghini", "우루스", "레부엘토", "테메라리오")),
    ("landrover", ("랜드로버", "land-rover", "land rover", "레인지로버", "디펜더", "defender")),
    ("jeep", ("지프", "jeep", "랭글러", "wrangler", "체로키", "cherokee")),
    ("rivian", ("리비안", "rivian", "r1s", "r1t", "r2")),
    ("lucid", ("루시드", "lucid", "그래비티", "gravity")),
    ("xiaomi", ("샤오미", "xiaomi", "su7", "yu7")),
    ("byd", ("byd", "비야디", "아토3", "atto3", "씰")),
    ("renault", ("르노", "renault", "그랑 콜레오스", "콜레오스", "koleos")),
    ("kgm", ("kgm", "kg모빌리티", "토레스", "액티언", "무쏘")),
    ("astonmartin", ("애스턴마틴", "aston-martin", "aston martin", "발할라", "valhalla", "밴티지")),
]


def _matched_brand_groups(text):
    low = (text or "").lower()
    if not low:
        return set()
    matched = set()
    for group_id, keywords in CAR_BRAND_MODEL_GROUPS:
        for kw in keywords:
            if kw.isascii():
                if re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z0-9])", low):
                    matched.add(group_id)
                    break
            else:
                if kw in low:
                    matched.add(group_id)
                    break
    return matched


def is_unrelated_brand_image(img_hint_text, article_context):
    """이미지 alt/캡션/파일명에 본문 핵심 브랜드와 전혀 무관한 타 브랜드·차종명이 명시된 경우 True"""
    if not img_hint_text or not article_context:
        return False
    img_brands = _matched_brand_groups(img_hint_text)
    if not img_brands:
        return False
    article_brands = _matched_brand_groups(article_context)
    if not article_brands:
        return False
    # 이미지가 가리키는 브랜드/차종 중 본문에 등장하는 브랜드가 단 하나도 없으면 타 기사 이미지로 간주
    return len(img_brands & article_brands) == 0


def is_other_article_link(tag, current_article_url):
    """<img>가 다른 기사/페이지로 이동하는 <a href> 내부에 있으면 True (이미지 확대 라이트박스는 허용)"""
    a_tag = tag.find_parent("a")
    if not a_tag:
        return False
    href = (a_tag.get("href") or "").strip()
    if not href or href.startswith(("#", "javascript:")):
        return False
    full_href = urljoin(current_article_url, href)
    parsed_href = urlparse(full_href)
    # 원본 이미지 파일 자체를 여는 라이트박스 링크는 허용
    if re.search(r"\.(jpe?g|png|webp|avif|bmp)$", parsed_href.path, re.I):
        return False
    # 현재 기사 URL과 동일하면 허용
    cur_p = urlparse(current_article_url)
    if parsed_href.netloc == cur_p.netloc and parsed_href.path.rstrip("/") == cur_p.path.rstrip("/") and parsed_href.query == cur_p.query:
        return False
    return True


def extract_article_details(url, feed_img="", feed_desc="", max_images=5):
    images = []  # [{"url": ..., "caption": ...}, ...] 형태로 저장
    fp_to_idx = {}
    text_content = ""
    article_context = ""
    safe_desc = feed_desc or ""
    is_korean_media = any(domain in url.lower() for domain in ("motorgraph.com", "carguy.kr", "autoherald.co.kr"))

    BAD_PARENT_TOKENS = (
        "reporter", "journalist", "profile", "author", "related", "recommend",
        "banner", "brand", "tag", "byline", "sidebar", "footer", "header",
        "nav", "widget", "sponsor", "promo", "share", "social", "popular",
        "more-news", "card", "inline-rival", "rival", "comment", "newsletter",
        "read-more", "also-read", "see-also", "trending", "ranking", "hot-news",
        "most-read", "editor-pick", "article-list", "news-list", "thumb-list",
        "poll", "next-article", "prev-article", "box-list",
    )
    AD_TOKEN_RE = re.compile(r"(?:^|[\s_-])ads?(?:$|[\s_-])|adslot|adbox|advert|adsense", re.I)

    def try_add_image(raw_src, caption="", alt_text="", skip_size_check=False, check_brand=True):
        if len(images) >= max_images:
            return
        full_url = normalize_img_url(url, raw_src)
        if not full_url or not full_url.startswith("http"):
            return
        lower_u = full_url.lower()
        if any(x in lower_u for x in BLOCKED_IMG_KEYWORDS):
            return
        if "{" in full_url or "}" in full_url or "\\u" in full_url:
            return
        if urlparse(lower_u).path.endswith((".svg", ".gif")):
            return

        if is_korean_media and "/news/photo/" not in lower_u:
            return

        # 타 브랜드/차종 썸네일(추천·관련 기사) 혼입 차단
        if check_brand and article_context:
            url_slug = os.path.basename(urlparse(full_url).path)
            hint_blob = f"{alt_text} {caption} {url_slug}".strip()
            if is_unrelated_brand_image(hint_blob, article_context):
                return

        fp = get_img_fingerprint(full_url)

        # 이미 og:image로 먼저 들어온 동일 이미지인데 본문 스캔에서 캡션이 발견되면 캡션만 보강!
        if fp and fp in fp_to_idx:
            existing_idx = fp_to_idx[fp]
            if caption and not images[existing_idx]["caption"]:
                images[existing_idx]["caption"] = caption
            return

        if not skip_size_check and not is_valid_large_image(full_url, min_width=450):
            return

        new_idx = len(images)
        images.append({"url": full_url, "caption": caption})
        if fp:
            fp_to_idx[fp] = new_idx

    def is_blocked_img_tag(img):
        # 다른 기사로 연결되는 링크(<a>) 내부 썸네일 이미지 무조건 제외
        if is_other_article_link(img, url):
            return True

        for p in img.parents:
            if not getattr(p, "get", None):
                continue
            if p.name in ("aside", "footer", "header", "nav"):
                return True
            p_attrs = (" ".join(p.get("class", [])) + " " + (p.get("id") or "")).lower()
            if any(bad in p_attrs for bad in BAD_PARENT_TOKENS) or AD_TOKEN_RE.search(p_attrs):
                return True

        img_cls = (" ".join(img.get("class", [])) + " " + (img.get("id") or "")).lower()
        if any(bad in img_cls for bad in ("logo", "icon", "avatar", "banner", "badge", "emoji", "card", "thumb")) or AD_TOKEN_RE.search(img_cls):
            return True

        w = str(img.get("width") or "").replace("px", "").strip()
        h = str(img.get("height") or "").replace("px", "").strip()
        if w.isdigit() and int(w) < 300:
            return True
        if h.isdigit() and int(h) < 180:
            return True
        return False

    def extract_src_from_img(img):
        return (
            img.get("data-full-src")
            or img.get("data-original")
            or img.get("data-lazy-src")
            or img.get("data-src")
            or img.get("data-img-url")
            or extract_best_from_srcset(img.get("data-srcset") or img.get("srcset"))
            or img.get("src")
        )

    def scan_container_images(container):
        if not container or len(images) >= max_images:
            return

        # 1) <picture> 내부 고화질 원본 수집
        for pic in container.find_all("picture"):
            if len(images) >= max_images:
                return
            img_in_pic = pic.find("img")
            if is_other_article_link(pic, url):
                continue
            if img_in_pic and is_blocked_img_tag(img_in_pic):
                continue
            alt_text = (img_in_pic.get("alt") or img_in_pic.get("title") or "") if img_in_pic else ""
            source_tags = pic.find_all("source")
            added_from_source = False
            for source_tag in source_tags:
                best_src = extract_best_from_srcset(
                    source_tag.get("data-srcset") or source_tag.get("srcset")
                )
                if best_src:
                    cap = extract_caption_from_tag(img_in_pic or pic)
                    before = len(images)
                    try_add_image(best_src, caption=cap, alt_text=alt_text)
                    if len(images) > before:
                        added_from_source = True
                        break
            if not added_from_source and img_in_pic:
                src = extract_src_from_img(img_in_pic)
                cap = extract_caption_from_tag(img_in_pic)
                try_add_image(src, caption=cap, alt_text=alt_text)

        # 2) 일반 <img> 태그 수집 + 캡션 추출
        for img in container.find_all("img"):
            if len(images) >= max_images:
                return
            if is_blocked_img_tag(img):
                continue
            src = extract_src_from_img(img)
            cap = extract_caption_from_tag(img)
            alt_text = img.get("alt") or img.get("title") or ""
            try_add_image(src, caption=cap, alt_text=alt_text)

        # 3) 지연 로딩 <noscript> 내부 <img> 보강 스캔 (동일 본문 컨테이너 한정)
        if len(images) < 3:
            for ns in container.find_all("noscript"):
                if len(images) >= max_images:
                    return
                if is_blocked_img_tag(ns):
                    continue
                ns_soup = BeautifulSoup(ns.decode_contents(), "html.parser")
                for img in ns_soup.find_all("img"):
                    src = extract_src_from_img(img)
                    cap = extract_caption_from_tag(img)
                    alt_text = img.get("alt") or img.get("title") or ""
                    try_add_image(src, caption=cap, alt_text=alt_text)
                    if len(images) >= max_images:
                        return

    try:
        raw_bytes = fetch_url_bytes(url, timeout=15, max_retries=2)
        html = decode_html_bytes(raw_bytes)
        soup = BeautifulSoup(html, "html.parser")

        # 순수 기사 본문 영역만 우선 특정 (추천·관련·사이드바·페이지 전체 탐색 금지)
        article_elem = (
            soup.find("div", id=re.compile(r"article-view-content-div|articleBody|news_body_area|postBody", re.I))
            or soup.find("div", class_=re.compile(r"article-body|article-content|article__body|m1-article-body|entry-content|post-content|view-content|content-body|story-body", re.I))
            or soup.find("article")
        )

        # 본문 텍스트와 제목을 먼저 추출해 브랜드/차종 일치 검증용 컨텍스트 구축
        page_title = ""
        h1_el = soup.find("h1")
        og_title = soup.find("meta", property="og:title")
        if h1_el:
            page_title = h1_el.get_text(" ", strip=True)
        elif og_title and og_title.get("content"):
            page_title = og_title["content"].strip()
        elif soup.title and soup.title.string:
            page_title = soup.title.string.strip()

        if article_elem:
            paragraphs = [
                p.get_text().strip()
                for p in article_elem.find_all(["p", "h2", "h3"])
                if len(p.get_text().strip()) > 20
            ]
            text_content = "\n\n".join(paragraphs)

        if (not text_content or len(text_content) < 80) and safe_desc:
            text_content = BeautifulSoup(safe_desc, "html.parser").get_text().strip()

        article_context = f"{page_title} {text_content[:1200]}".strip()

        # 1. og:image 메타 태그 (대표 이미지 1순위)
        og_img = soup.find("meta", property="og:image")
        og_alt = soup.find("meta", property="og:image:alt")
        og_caption = clean_caption_text(og_alt["content"]) if (og_alt and og_alt.get("content")) else ""
        if og_img and og_img.get("content"):
            try_add_image(og_img["content"], caption=og_caption, skip_size_check=True, check_brand=False)

        if not images and feed_img:
            try_add_image(feed_img, skip_size_check=True, check_brand=False)

        # 2. 순수 기사 본문 컨테이너 내부만 스캔 (외부 갤러리/추천 영역 스캔 금지)
        if article_elem:
            scan_container_images(article_elem)

    except Exception as e:
        print(f"본문 파싱 예외: {e}")
        if safe_desc:
            text_content = BeautifulSoup(safe_desc, "html.parser").get_text().strip()

    return text_content[:4000], images

def generate_article_content(api_key, source, category, original_title, raw_text, images=None):
    client = genai.Client(api_key=api_key, http_options={"timeout": 60000})

    # 영문 등 외국어 캡션이 있는 이미지만 추출해 번역 요청 목록 구성
    caption_lines = []
    if images:
        for idx, img in enumerate(images):
            cap = img.get("caption", "").strip() if isinstance(img, dict) else ""
            if cap and re.search(r"[a-zA-Z]{3,}", cap):
                caption_lines.append(f"{idx}: {cap}")

    caption_instruction = ""
    if caption_lines:
        joined_caps = "\n".join(caption_lines)
        caption_instruction = f"""

[이미지 캡션 한국어 요약 번역 대상]
{joined_caps}

7. 위 [이미지 캡션 한국어 요약 번역 대상]에 있는 영문 사진 설명을 자동차 매거진 사진 캡션에 어울리는 간결한 한국어 명사구(15~25자 내외, 예: '2027년형 애스턴마틴 발할라 전면부 모습')로 번역하여, 기사 본문이 모두 끝난 맨 마지막 줄 아래에 아래 형식으로만 출력하세요.
[IMG_CAPTIONS]
번호: 한국어 캡션
[/IMG_CAPTIONS]
"""

    prompt = f"""
당신은 프리미엄 자동차 전문 웹진 'CARISSUE(카이슈)'의 수석 에디터입니다.
아래 출처({source}, 분류: {category})의 원문을 바탕으로 모바일 가독성이 뛰어난 한국어 자동차 매거진 기사를 작성하세요.

[원문 정보]
제목: {original_title}
내용:
{raw_text}

[엄격한 작성 규칙]
1. 첫 줄은 반드시 `# 제목` 형식으로 매력적인 한국어 헤드라인 1줄만 작성하세요.
2. 둘째 줄은 반드시 `## 부제목` 형식으로 핵심 요약 1줄만 작성하세요.
3. 분량 조절: 원문 내용의 밀도와 길이에 자연스럽게 비례하여 작성하세요. 짧은 단신이나 보도자료는 억지로 늘리지 말고 4~5문단 내외로 핵심만 간결하게 정리하고, 원문이 풍부한 심층 기사는 6~8문단 내외로 깊이 있게 구성하세요.
4. 섹션 구성: 내용의 흐름에 따라 2~4개의 섹션으로 나누고, 각 섹션 시작 전 반드시 `### 짧은 소제목` (15자 내외)을 붙이세요.
5. 모바일 문단 호흡: 한 문단은 모바일 화면에서 3~4줄로 편하게 읽히도록 2~3문장(약 100~140자) 분량으로 끊어 작성하고, 문단과 문단 사이에는 반드시 빈 줄을 넣으세요.
6. 본문 문단에는 `#` 기호나 굵은 마크다운 제목을 쓰지 말고 자연스러운 기사 문장으로 작성하되, 단순 단어/숫자 대신 **각 소제목(섹션)별로 가장 중요한 핵심 문장 1개 전체(25~90자 내외, 1~2줄 분량)**를 `<mark>핵심 문장 전체.</mark>` 태그로 감싸 강조하세요.{caption_instruction}
"""
    max_retries = 2
    for attempt in range(max_retries + 1):
        try:
            interaction = client.interactions.create(
                model=config.GEMINI_MODEL,
                input=prompt
            )
            return interaction.output_text.strip()
        except Exception as e:
            print(f"Gemini API 에러 (시도 {attempt + 1}/{max_retries + 1}): {e}")
            if attempt < max_retries:
                wait_sec = 2 * (attempt + 1)
                print(f"{wait_sec}초 후 Gemini API 재시도...")
                time.sleep(wait_sec)
    print("Gemini API 최대 재시도 초과로 해당 기사를 건너뜁니다.")
    return None
