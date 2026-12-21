# insta_publisher.py - CARISSUE 인스타그램(@carissuemag) 3장 캐러셀 자동 생성 및 Graph API v27.0 발행기
import argparse
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
import config
import insta_card_gen

KST = timezone(timedelta(hours=9))
STATE_FILE = os.path.join("data", "insta_published.json")
PENDING_FILE = os.path.join("data", "insta_pending.json")
GRAPH_BASE = "https://graph.facebook.com/v27.0"
USER_AGENT = "CarIssueBot/1.0 (https://carissue.koo1000.com; shineoooh@gmail.com)"

BLOCKED_IMG_KEYWORDS = (
    "logo", "icon", "banner", "btn", "favicon", "avatar", "ad_", "ads/",
    "advert", "adsense", "doubleclick", "googlesyndication", "sponsor", "promo",
    "blank", "placeholder", "spinner", "pixel", "sprite", "sns", "share",
    "badge", "author", "profile", "reporter", "journalist", "watermark",
    "/assets/vs/", "/assets/logo", "/assets/favicon", "/assets/apple-touch",
)

EXCLUDED_CONTAINER_CLASSES = {
    "inline-rival-card", "related-wrap", "sidebar-wrap", "google-pref-wrap",
    "ad-in-article", "ad-bottom", "ad-multiplex", "poll-widget", "copyright-notice",
}

EXCLUDED_PARENT_TOKENS = (
    "related", "recommend", "popular", "sidebar", "footer", "header", "nav",
    "banner", "card", "inline-rival", "rival", "poll", "widget", "sponsor",
    "promo", "author", "reporter", "journalist", "profile", "more-news",
    "read-more", "also-read", "trending", "ranking",
)
AD_TOKEN_RE = re.compile(r"(?:^|[\s_-])ads?(?:$|[\s_-])|adslot|adbox|advert|adsense", re.I)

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

CAPTION_PROFILE_CTA = "👉 자세한 제원·가격 비교는 프로필 링크(@carissuemag)에서 확인하세요!"


NO_NEW_ARTICLES_MSG = "No new articles to publish to Instagram. Skipping."


def normalize_title(title):
    """비교용 제목 정규화: 따옴표·기호·공백 제거 후 소문자화"""
    if not title:
        return ""
    return re.sub(r"[^\w가-힣]+", "", title.strip().lower())


def normalize_article_url(url):
    """비교용 기사 URL 정규화: 쿼리·프래그먼트·후행 슬래시 제거 후 소문자화"""
    if not url:
        return ""
    u = url.strip()
    if not u:
        return ""
    parsed = urlparse(u)
    if parsed.scheme and parsed.netloc:
        return f"{parsed.scheme.lower()}://{parsed.netloc.lower()}{parsed.path.rstrip('/')}".lower()
    return u.rstrip("/").lower()


def load_state():
    state = {
        "articles": [],
        "bigmatches": [],
        "urls": [],
        "normalized_titles": [],
        "records": [],
    }
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            state["articles"] = list(loaded.get("articles", []))
            state["bigmatches"] = list(loaded.get("bigmatches", []))
            state["urls"] = list(loaded.get("urls", []))
            state["normalized_titles"] = list(loaded.get("normalized_titles", []))
            state["records"] = list(loaded.get("records", []))
    return state


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def clear_pending_file():
    if os.path.exists(PENDING_FILE):
        try:
            os.remove(PENDING_FILE)
        except OSError:
            pass


def _extract_title_fast(fpath):
    """HTML 파일에서 기사 <h1> 제목만 빠르게 추출"""
    try:
        with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
            head = f.read(16000)
        m = re.search(r'<h1[^>]*class=["\'][^"\']*post-title[^"\']*["\'][^>]*>(.*?)</h1>', head, flags=re.I | re.S)
        if not m:
            m = re.search(r"<h1[^>]*>(.*?)</h1>", head, flags=re.I | re.S)
        if m:
            return re.sub(r"<[^>]+>", "", m.group(1)).strip()
    except Exception:
        pass
    return ""


def build_published_index(state):
    """이력 파일의 기사 ID(slug), 정규화 URL, 정규화 제목 인덱스를 통합 구축"""
    ids = set()
    urls = set()
    titles = set()

    for pid in state.get("articles", []):
        if not pid:
            continue
        pid_clean = str(pid).strip().replace(".html", "")
        ids.add(pid_clean)
        urls.add(normalize_article_url(f"{config.SITE_URL}/posts/{pid_clean}.html"))
        fpath = os.path.join(config.POSTS_DIR, f"{pid_clean}.html")
        if os.path.exists(fpath):
            t = _extract_title_fast(fpath)
            nt = normalize_title(t)
            if nt:
                titles.add(nt)

    for u in state.get("urls", []):
        nu = normalize_article_url(str(u))
        if nu:
            urls.add(nu)

    for t in state.get("normalized_titles", []):
        nt = normalize_title(str(t))
        if nt:
            titles.add(nt)

    for rec in state.get("records", []):
        if not isinstance(rec, dict):
            continue
        if rec.get("id"):
            ids.add(str(rec["id"]).strip().replace(".html", ""))
        if rec.get("url"):
            urls.add(normalize_article_url(str(rec["url"])))
        if rec.get("title"):
            nt = normalize_title(str(rec["title"]))
            if nt:
                titles.add(nt)
        if rec.get("normalized_title"):
            nt = normalize_title(str(rec["normalized_title"]))
            if nt:
                titles.add(nt)

    return {"ids": ids, "urls": urls, "titles": titles}


def is_article_already_published(state, post_id="", article_url="", title="", index=None):
    """기사 ID(slug) / 정규화 URL / 정규화 제목 중 하나라도 이력에 있으면 (True, 사유) 반환"""
    idx = index or build_published_index(state)
    pid_clean = (post_id or "").strip().replace(".html", "")
    if pid_clean and pid_clean in idx["ids"]:
        return True, f"id={pid_clean}"
    nu = normalize_article_url(article_url)
    if nu and nu in idx["urls"]:
        return True, f"url={nu}"
    nt = normalize_title(title)
    if nt and nt in idx["titles"]:
        return True, f"title={title}"
    return False, ""


def record_published(state, mode, item_id, article_url="", title="", media_id=""):
    """발행 완료된 기사/빅매치의 ID, URL, 정규화 제목을 이력 파일에 즉시 기록"""
    if mode == "article":
        pid_clean = (item_id or "").strip().replace(".html", "")
        if pid_clean and pid_clean not in state["articles"]:
            state["articles"].append(pid_clean)
        norm_url = normalize_article_url(article_url or f"{config.SITE_URL}/posts/{pid_clean}.html")
        if norm_url and norm_url not in state["urls"]:
            state["urls"].append(norm_url)
        norm_title = normalize_title(title)
        if norm_title and norm_title not in state["normalized_titles"]:
            state["normalized_titles"].append(norm_title)
        existing_rec_ids = {r.get("id") for r in state.get("records", []) if isinstance(r, dict)}
        if pid_clean and pid_clean not in existing_rec_ids:
            state["records"].append({
                "id": pid_clean,
                "url": norm_url,
                "title": (title or "").strip(),
                "normalized_title": norm_title,
                "media_id": str(media_id or ""),
                "published_at": datetime.now(KST).isoformat(),
            })
    else:
        if item_id and item_id not in state["bigmatches"]:
            state["bigmatches"].append(item_id)
    save_state(state)


def strip_urls(text):
    """인스타그램 캡션에 어떠한 직링크/도메인 URL도 남지 않도록 완전히 제거"""
    if not text:
        return ""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"\bwww\.\S+", "", cleaned)
    cleaned = re.sub(r"carissue\.koo1000\.com\S*", "", cleaned, flags=re.I)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def get_img_fingerprint(img_url):
    """확장자(.jpg/.webp) 및 CDN 크기 변형(l-intro vs intro, s1/s3 등) 중복 이미지 판별"""
    parsed = urlparse(img_url)
    path = parsed.path

    mgl_match = re.search(r"/images/mgl/([a-zA-Z0-9]+)/", path)
    if mgl_match:
        return f"mgl_{mgl_match.group(1).lower()}"

    fname = os.path.basename(path).lower()
    stem = re.sub(r"\.(jpe?g|png|webp|avif|jfif)$", "", fname)
    stem = re.sub(r"^(?:xl|l|m|s|thumb|small|medium|large)-", "", stem)
    stem = re.sub(r"[-_]\d+x\d+$", "", stem)
    stem = re.sub(r"[-_](?:thumb|small|medium|large|scaled|s|m|l)$", "", stem)

    qs = parse_qs(parsed.query)
    id_part = ""
    for key in ("id", "img", "file", "idx", "photo"):
        if key in qs and qs[key]:
            id_part = f"_{key}={qs[key][0]}"
            break

    return f"{stem}{id_part}" if stem else img_url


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
    """이미지 alt/캡션/파일명이 기사 본문 브랜드와 무관한 타 브랜드·차종을 명시하면 True"""
    if not img_hint_text or not article_context:
        return False
    img_brands = _matched_brand_groups(img_hint_text)
    if not img_brands:
        return False
    article_brands = _matched_brand_groups(article_context)
    if not article_brands:
        return False
    return len(img_brands & article_brands) == 0


def _is_inside_other_article_link(tag):
    """다른 기사 페이지로 이동하는 <a href> 내부 썸네일 이미지 차단"""
    a_tag = tag.find_parent("a")
    if not a_tag:
        return False
    href = (a_tag.get("href") or "").strip()
    if not href or href.startswith(("#", "javascript:")):
        return False
    if re.search(r"\.(jpe?g|png|webp|avif|bmp)(?:\?.*)?$", href, re.I):
        return False
    return True


def _is_inside_excluded_container(tag):
    for parent in tag.parents:
        if not getattr(parent, "get", None):
            continue
        if parent.name in ("header", "footer", "aside", "nav"):
            return True
        classes = parent.get("class") or []
        if any(c in EXCLUDED_CONTAINER_CLASSES for c in classes):
            return True
        p_attrs = (" ".join(classes) + " " + (parent.get("id") or "")).lower()
        if any(tok in p_attrs for tok in EXCLUDED_PARENT_TOKENS) or AD_TOKEN_RE.search(p_attrs):
            return True
    return False


def extract_article_images(soup, max_images=3, article_context=""):
    """기사 HTML에서 관련·추천·배너·라이벌·타브랜드 이미지를 철저히 배제하고 순수 본문 차량 사진 최대 3장 수집"""
    imgs = []
    seen_fps = set()

    def add_url(u, alt_text="", caption="", check_brand=True):
        if not u or len(imgs) >= max_images:
            return
        u = u.strip()
        if not u or u.startswith(("data:", "blob:")):
            return
        low = u.lower()
        if any(k in low for k in BLOCKED_IMG_KEYWORDS):
            return
        if urlparse(low).path.endswith((".svg", ".gif")):
            return
        # 로컬 상대 경로(/assets/...)는 기사 원문 차량 사진이 아니므로 제외
        if u.startswith("/") and not u.startswith("//"):
            return
        if u.startswith("//"):
            u = "https:" + u
        if check_brand and article_context:
            url_slug = os.path.basename(urlparse(u).path)
            hint_blob = f"{alt_text} {caption} {url_slug}".strip()
            if is_unrelated_brand_image(hint_blob, article_context):
                return
        fp = get_img_fingerprint(u)
        if fp in seen_fps:
            return
        seen_fps.add(fp)
        imgs.append(u)

    # 1순위: 기사 대표 이미지 (가장 확실한 메인 차량 사진)
    feat = soup.select_one(".featured-img-wrap img")
    if feat:
        add_url(feat.get("src") or feat.get("data-src"), alt_text=feat.get("alt") or "", check_brand=False)

    # 2순위: 순수 기사 본문 figure.content-img 차량 이미지
    article_el = soup.find("article", class_="post-content") or soup.find("article")
    if article_el:
        for fig in article_el.select("figure.content-img"):
            if len(imgs) >= max_images:
                break
            if _is_inside_excluded_container(fig):
                continue
            img_tag = fig.find("img")
            if not img_tag or _is_inside_other_article_link(img_tag):
                continue
            cap_el = fig.find("figcaption")
            cap_txt = cap_el.get_text(" ", strip=True) if cap_el else ""
            add_url(
                img_tag.get("data-src") or img_tag.get("src"),
                alt_text=img_tag.get("alt") or "",
                caption=cap_txt,
                check_brand=True,
            )

        # 3순위: 기사 본문 내 일반 <img> (추천·관련·카드·링크 썸네일 철저 제외)
        if len(imgs) < max_images:
            for img_tag in article_el.find_all("img"):
                if len(imgs) >= max_images:
                    break
                if _is_inside_excluded_container(img_tag) or _is_inside_other_article_link(img_tag):
                    continue
                add_url(
                    img_tag.get("data-src") or img_tag.get("src"),
                    alt_text=img_tag.get("alt") or "",
                    check_brand=True,
                )

    # 4순위: JSON-LD NewsArticle.image 배열 (타 브랜드 이미지 필터 적용)
    if len(imgs) < max_images:
        schema_script = soup.find("script", type="application/ld+json")
        if schema_script and schema_script.string:
            try:
                s_data = json.loads(schema_script.string.strip())
                s_imgs = s_data.get("image", [])
                if isinstance(s_imgs, str):
                    s_imgs = [s_imgs]
                for u in s_imgs:
                    if len(imgs) >= max_images:
                        break
                    if isinstance(u, str):
                        add_url(u, check_brand=True)
            except Exception:
                pass

    # 5순위: og:image 메타 태그 폴백 (대표 사진이 없을 때만)
    if not imgs:
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            add_url(og_img["content"], check_brand=False)

    return imgs[:max_images]


def _extract_article_sections(article_el):
    """기사 본문에서 (소제목 h3, 문단 리스트) 구조 추출"""
    sections = []
    if not article_el:
        return sections

    cur_heading = ""
    cur_paras = []
    for child in article_el.children:
        tag_name = getattr(child, "name", None)
        if not tag_name:
            continue
        classes = child.get("class") or []
        if any(c in EXCLUDED_CONTAINER_CLASSES for c in classes):
            continue
        if tag_name in ("h2", "h3"):
            if cur_heading or cur_paras:
                sections.append((cur_heading, cur_paras))
            cur_heading = child.get_text(" ", strip=True)
            cur_paras = []
        elif tag_name == "p":
            txt = child.get_text(" ", strip=True)
            if len(txt) > 15:
                cur_paras.append(txt)
    if cur_heading or cur_paras:
        sections.append((cur_heading, cur_paras))
    return sections


def _trim_two_sentences(text, max_chars=120):
    """문단에서 자연스러운 2문장을 추출해 2~3줄 카드 본문 길이에 최적화"""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return ""
    # 소수점을 보존하며 문장 분리
    sents = re.split(r"(?<!\d)(?<=[.!?])\s+", cleaned)
    selected = []
    total = 0
    for s in sents:
        s = s.strip()
        if not s:
            continue
        if len(selected) == 0:
            selected.append(s)
            total = len(s)
        elif len(selected) == 1 and total + len(s) + 1 <= max_chars + 25:
            selected.append(s)
            total += len(s) + 1
            break
        else:
            break
    return " ".join(selected)


def _extract_first_sentence(text, max_chars=65):
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return ""
    sents = re.split(r"(?<!\d)(?<=[.!?])\s+", cleaned)
    first = sents[0].strip() if sents else cleaned
    if len(first) > max_chars:
        first = first[: max_chars - 1].rstrip("., ") + "…"
    return first


def _build_fallback_summary(title, subtitle, body_text, sections=None):
    """Gemini API 미사용·오류 시 기사 HTML의 소제목(h3)과 문단(p)으로 에디토리얼 3장 카피 구성"""
    sections = sections or []
    all_paras = [p.strip() for p in body_text.split("\n") if len(p.strip()) > 20]

    # 슬라이드 2 소제목 & 2문장 본문
    if sections and sections[0][0]:
        s2_title = sections[0][0]
        s2_raw = " ".join(sections[0][1][:2]) if sections[0][1] else (all_paras[0] if all_paras else subtitle or title)
    else:
        s2_title = "핵심 변화 포인트"
        s2_raw = all_paras[0] if all_paras else (subtitle or title)
    s2_body = _trim_two_sentences(s2_raw, max_chars=115)

    # 슬라이드 3 결론 소제목 & 2문장 본문
    if len(sections) >= 2 and sections[-1][0]:
        s3_title = sections[-1][0]
        s3_raw = " ".join(sections[-1][1][:2]) if sections[-1][1] else (all_paras[-1] if all_paras else subtitle or title)
    else:
        s3_title = "시장 전망과 핵심 요약"
        s3_raw = all_paras[-1] if len(all_paras) >= 2 else (subtitle or title)
    s3_body = _trim_two_sentences(s3_raw, max_chars=115)

    # 캡션용 핵심 3포인트
    points = []
    for p in all_paras:
        pt = _extract_first_sentence(p, max_chars=60)
        if pt and pt not in points:
            points.append(pt)
        if len(points) >= 3:
            break
    while len(points) < 3:
        filler = subtitle if (subtitle and subtitle not in points) else title
        points.append(filler)

    return {
        "slide2_title": s2_title,
        "slide2_body": s2_body,
        "slide3_title": s3_title,
        "slide3_body": s3_body,
        "points": points[:3],
        "conclusion": s3_title,
        "hashtags": ["#CARISSUE", "#자동차뉴스", "#신차소식", "#자동차매거진", "#드라이브", "#카스타그램"],
    }


def extract_summary_with_gemini(title, subtitle, body_text, sections=None):
    """Gemini API로 에디토리얼 3장 카드뉴스 카피, 캡션 3줄 요약, 해시태그 추출 (실패 시 안전 폴백)"""
    fallback = _build_fallback_summary(title, subtitle, body_text, sections=sections)
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return fallback

    prompt = f"""
당신은 프리미엄 자동차 에디토리얼 매거진 'CARISSUE'의 인스타그램 에디터입니다.
다음 자동차 기사를 바탕으로 3장 카드뉴스와 인스타그램 캡션용 JSON을 작성하세요.
URL이나 도메인 주소는 절대 포함하지 마세요. 반드시 순수 JSON 객체만 출력하세요.

형식:
{{
  "slide2_title": "슬라이드 2 굵은 흰색 1줄 소제목 (12~20자, 마침표 없음)",
  "slide2_body": "슬라이드 2 핵심 스토리 2문장 (총 80~115자). 첫 번째 문장은 핵심 팩트를 강렬하게, 두 번째 문장은 구체적 디테일을 자연스럽게 이어 작성.",
  "slide3_title": "슬라이드 3 결론 1줄 소제목 (12~20자, 마침표 없음)",
  "slide3_body": "슬라이드 3 핵심 결론 및 시장 전망 2문장 (총 80~115자). 첫 번째 문장은 핵심 결론을 힘 있게, 두 번째 문장은 향후 일정이나 관전 포인트를 정리.",
  "points": ["캡션 요약 1 (45자 이내)", "캡션 요약 2 (45자 이내)", "캡션 요약 3 (45자 이내)"],
  "conclusion": "한 줄 핵심 결론 (40자 이내)",
  "hashtags": ["#CARISSUE", "#브랜드또는모델명", "#해시태그3", "#해시태그4", "#해시태그5", "#해시태그6"]
}}

제목: {title}
부제목: {subtitle}
본문:
{body_text[:2600]}
"""
    try:
        from google import genai
        client = genai.Client(api_key=api_key, http_options={"timeout": 45000})
        interaction = client.interactions.create(model=config.GEMINI_MODEL, input=prompt)
        raw = interaction.output_text.strip()
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            pts = parsed.get("points") if isinstance(parsed.get("points"), list) else []
            pts = [strip_urls(str(x)) for x in pts if str(x).strip()][:3]
            if len(pts) < 3:
                pts = fallback["points"]
            raw_tags = parsed.get("hashtags") if isinstance(parsed.get("hashtags"), list) else fallback["hashtags"]
            tags = []
            for t in raw_tags[:8]:
                t_clean = strip_urls(str(t)).replace(" ", "")
                if t_clean:
                    tags.append(t_clean if t_clean.startswith("#") else f"#{t_clean}")
            return {
                "slide2_title": strip_urls(str(parsed.get("slide2_title") or fallback["slide2_title"])),
                "slide2_body": strip_urls(str(parsed.get("slide2_body") or fallback["slide2_body"])),
                "slide3_title": strip_urls(str(parsed.get("slide3_title") or fallback["slide3_title"])),
                "slide3_body": strip_urls(str(parsed.get("slide3_body") or fallback["slide3_body"])),
                "points": pts,
                "conclusion": strip_urls(str(parsed.get("conclusion") or fallback["conclusion"])),
                "hashtags": tags or fallback["hashtags"],
            }
    except Exception as e:
        print(f"[Gemini 요약 폴백] {e}")
    return fallback


def parse_article_html(fpath):
    """저장된 기사 HTML에서 제목, 부제목, 카테고리, 최대 3장 이미지, 본문·섹션 추출"""
    post_id = os.path.basename(fpath).replace(".html", "")
    with open(fpath, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f.read(), "html.parser")

    h1 = soup.find("h1", class_="post-title") or soup.find("h1")
    sub = soup.find("div", class_="post-sub")
    cat = soup.find("span", class_="badge-red")
    article_el = soup.find("article", class_="post-content") or soup.find("article")
    sections = _extract_article_sections(article_el)

    paras = []
    if article_el:
        for p in article_el.find_all("p"):
            if _is_inside_excluded_container(p):
                continue
            txt = p.get_text(" ", strip=True)
            if txt:
                paras.append(txt)
    body_text = "\n".join(paras)
    if not h1 or not body_text:
        return None

    title_txt = h1.get_text(" ", strip=True)
    sub_txt = sub.get_text(" ", strip=True) if sub else ""
    article_context = f"{title_txt} {sub_txt} {body_text[:1200]}"
    images = extract_article_images(soup, max_images=3, article_context=article_context)

    return {
        "id": post_id,
        "title": title_txt,
        "subtitle": sub_txt,
        "category": cat.get_text(" ", strip=True) if cat else "국내 이슈",
        "images": images,
        "sections": sections,
        "body": body_text,
        "article_url": f"{config.SITE_URL}/posts/{post_id}.html",
    }


def pick_next_unpublished_article(state, target_post_id=None):
    if not os.path.exists(config.POSTS_DIR):
        return None
    pub_index = build_published_index(state)

    if target_post_id:
        fname = target_post_id if target_post_id.endswith(".html") else f"{target_post_id}.html"
        fpath = os.path.join(config.POSTS_DIR, fname)
        if not os.path.exists(fpath):
            print(f"[WARN] 지정된 기사 파일이 없습니다: {fpath}")
            return None
        item = parse_article_html(fpath)
        if not item:
            return None
        is_dup, reason = is_article_already_published(
            state, item["id"], item["article_url"], item["title"], index=pub_index
        )
        if is_dup:
            print(f"[SKIP] 이미 발행된 기사입니다 ({reason}): {item['id']} - {item['title']}")
            return None
        return item

    files = sorted(
        [f for f in os.listdir(config.POSTS_DIR) if f.startswith("post_") and f.endswith(".html")],
        reverse=True,
    )
    for fname in files:
        post_id = fname.replace(".html", "")
        article_url = f"{config.SITE_URL}/posts/{post_id}.html"
        if post_id in pub_index["ids"] or normalize_article_url(article_url) in pub_index["urls"]:
            continue
        item = parse_article_html(os.path.join(config.POSTS_DIR, fname))
        if not item:
            continue
        is_dup, reason = is_article_already_published(
            state, item["id"], item["article_url"], item["title"], index=pub_index
        )
        if is_dup:
            print(f"[SKIP] 중복 이력 감지로 건너뜀 ({reason}): {item['id']} - {item['title']}")
            continue
        return item
    return None


def build_article_caption(title, points, hashtags):
    """URL 직링크를 완전히 배제한 인스타그램 기사 게시물 캡션 생성"""
    clean_title = strip_urls(title)
    clean_pts = [strip_urls(p) for p in points[:3]]
    hashtags_str = " ".join(strip_urls(h) for h in hashtags if strip_urls(h))
    caption = (
        f"{clean_title}\n\n"
        f"01. {clean_pts[0]}\n"
        f"02. {clean_pts[1]}\n"
        f"03. {clean_pts[2]}\n\n"
        f"{CAPTION_PROFILE_CTA}\n\n"
        f"{hashtags_str}"
    )
    return strip_urls(caption)


def build_bigmatch_caption(match_data, total_votes=0):
    """URL 직링크를 완전히 배제한 주간 빅매치 인스타그램 캡션 생성"""
    is_low_traffic = total_votes < 10
    status_line = (
        "🔥 박빙 승부 진행 중! 당신의 선택은?"
        if is_low_traffic
        else f"📊 현재 총 {total_votes:,}명 참여 중! 실시간 득표율을 확인하세요."
    )
    caption = (
        f"[WEEKLY BIG MATCH] {match_data['title_a']} VS {match_data['title_b']}\n\n"
        f"{status_line}\n"
        f"• {match_data['short_a']}: {match_data['sub_a']}\n"
        f"• {match_data['short_b']}: {match_data['sub_b']}\n\n"
        f"{CAPTION_PROFILE_CTA}\n\n"
        f"#CARISSUE #자동차라이벌전 #빅매치투표 "
        f"#{match_data['short_a'].replace(' ', '')} #{match_data['short_b'].replace(' ', '')} #카스타그램"
    )
    return strip_urls(caption)


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _build_versioned_image_manifest(card_paths):
    """각 카드 이미지의 SHA-256 해시를 기록하고 ?v=<sha8> 버전 URL을 생성해 구버전 캐시 재사용 원천 차단"""
    urls = []
    hashes = []
    for p in card_paths:
        sha = _file_sha256(p)
        rel = p.replace(os.sep, "/")
        urls.append(f"{config.SITE_URL}/{rel}?v={sha[:8]}")
        hashes.append(sha)
    return urls, hashes


def prepare_article(state, target_post_id=None):
    item = pick_next_unpublished_article(state, target_post_id=target_post_id)
    if not item:
        clear_pending_file()
        print(NO_NEW_ARTICLES_MSG)
        return None
    print(f"[PREPARE] 기사 카드뉴스 생성: {item['id']} - {item['title']} (수집 이미지 {len(item['images'])}장)")
    summary = extract_summary_with_gemini(
        item["title"], item["subtitle"], item["body"], sections=item.get("sections")
    )
    card_paths = insta_card_gen.generate_article_cards(
        item["id"],
        item["title"],
        item["subtitle"],
        item["category"],
        item["images"],
        summary["points"],
        summary["conclusion"],
        slide2_title=summary["slide2_title"],
        slide2_body=summary["slide2_body"],
        slide3_title=summary["slide3_title"],
        slide3_body=summary["slide3_body"],
    )
    caption = build_article_caption(item["title"], summary["points"], summary["hashtags"])
    image_urls, image_sha256s = _build_versioned_image_manifest(card_paths)
    manifest = {
        "mode": "article",
        "item_id": item["id"],
        "title": item["title"],
        "article_url": item["article_url"],
        "image_urls": image_urls,
        "image_sha256s": image_sha256s,
        "caption": caption,
    }
    os.makedirs(os.path.dirname(PENDING_FILE), exist_ok=True)
    with open(PENDING_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"[OK] 카드 3장 생성 완료: {card_paths}")
    return manifest


def prepare_bigmatch(state):
    if not os.path.exists("matches.json"):
        clear_pending_file()
        print("[WARN] matches.json이 없습니다.")
        print(NO_NEW_ARTICLES_MSG)
        return None
    with open("matches.json", "r", encoding="utf-8") as f:
        matches = json.load(f)
    now_kst = datetime.now(KST)
    iso_year, iso_week, _ = now_kst.isocalendar()
    idx = (iso_year * 53 + iso_week) % len(matches)
    match_data = matches[idx]
    week_key = f"{iso_year}-W{iso_week:02d}"
    item_id = f"{week_key}:{match_data['id']}"

    if item_id in set(state.get("bigmatches", [])):
        clear_pending_file()
        print(f"[INFO] 이번 주 빅매치({item_id})는 이미 발행되었습니다.")
        print(NO_NEW_ARTICLES_MSG)
        return None

    # 실제 누적 투표수 확인 (정적 사이트 서버리스 환경 기본값 0 -> 10표 미만 방어 로직 자동 작동)
    total_votes = int(match_data.get("live_votes", 0))
    card_paths = insta_card_gen.generate_bigmatch_cards(match_data, week_key, total_votes=total_votes)
    is_low_traffic = total_votes < 10
    caption = build_bigmatch_caption(match_data, total_votes=total_votes)
    image_urls, image_sha256s = _build_versioned_image_manifest(card_paths)
    manifest = {
        "mode": "bigmatch",
        "item_id": item_id,
        "title": f"{match_data['title_a']} VS {match_data['title_b']}",
        "article_url": f"{config.SITE_URL}/rivals.html",
        "image_urls": image_urls,
        "image_sha256s": image_sha256s,
        "caption": caption,
    }
    os.makedirs(os.path.dirname(PENDING_FILE), exist_ok=True)
    with open(PENDING_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"[OK] 빅매치 카드 3장 생성 완료 (votes={total_votes}, low_traffic={is_low_traffic}): {card_paths}")
    return manifest


def check_url_accessible(url, expected_sha256=None, max_retries=16, interval_sec=15):
    """Cloudflare Pages 빌드·배포 반영 지연을 고려해 최대 240초(15초 x 16회) GET + 캐시 우회 + SHA-256 일치 검증"""
    sep = "&" if "?" in url else "?"
    for attempt in range(1, max_retries + 1):
        bust_url = f"{url}{sep}t={int(time.time() * 1000)}"
        try:
            req = urllib.request.Request(
                bust_url,
                method="GET",
                headers={
                    "User-Agent": USER_AGENT,
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                },
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    body = resp.read() if expected_sha256 else resp.read(64)
                    if expected_sha256:
                        actual_sha = hashlib.sha256(body).hexdigest()
                        if actual_sha != expected_sha256:
                            print(
                                f"[WAIT] 구버전 캐시 감지 - 최신 빌드 반영 대기 ({attempt}/{max_retries}, "
                                f"{interval_sec}s 후 재시도): {url} (remote={actual_sha[:8]} != local={expected_sha256[:8]})"
                            )
                            if attempt < max_retries:
                                time.sleep(interval_sec)
                            continue
                    print(f"[OK] 공개 URL 최신 파일 확인 ({attempt}/{max_retries}): {url}")
                    return True
        except Exception as e:
            print(f"[WAIT] 공개 URL 반영 대기 ({attempt}/{max_retries}, {interval_sec}s 후 재시도): {url} -> {e}")
        if attempt < max_retries:
            time.sleep(interval_sec)
    return False


def graph_post(endpoint, params):
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(f"{GRAPH_BASE}/{endpoint}", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        print(f"[IG ERROR] POST {endpoint} -> HTTP {e.code}: {err_body}")
        raise


def graph_get(endpoint, params):
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{GRAPH_BASE}/{endpoint}?{qs}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_body = ""
        try:
            err_body = e.read().decode("utf-8", errors="ignore")
        except Exception:
            pass
        print(f"[IG ERROR] GET {endpoint} -> HTTP {e.code}: {err_body}")
        raise


def find_matching_live_ig_media(ig_user_id, access_token, title_or_headline, limit=12):
    """실제 인스타그램 피드 최근 게시물 중 동일 제목 게시물이 이미 올라가 있는지 대조"""
    target_norm = normalize_title(title_or_headline)
    if not target_norm:
        return None
    try:
        res = graph_get(
            f"{ig_user_id}/media",
            {"fields": "id,caption,timestamp", "limit": str(limit), "access_token": access_token},
        )
        for item in res.get("data", []):
            cap = (item.get("caption") or "").strip()
            first_line = cap.splitlines()[0].strip() if cap else ""
            if normalize_title(first_line) == target_norm:
                return item.get("id")
    except Exception as e:
        print(f"[WARN] 인스타그램 최근 피드 중복 대조 생략: {e}")
    return None


def wait_container_finished(container_id, access_token, timeout_sec=60):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        res = graph_get(container_id, {"fields": "status_code", "access_token": access_token})
        status = res.get("status_code")
        if status == "FINISHED":
            return True
        if status == "ERROR":
            raise RuntimeError(f"IG container error: {res}")
        time.sleep(4)
    raise TimeoutError(f"IG container {container_id} did not finish in time")


def publish_pending(dry_run=False):
    if not os.path.exists(PENDING_FILE):
        print(NO_NEW_ARTICLES_MSG)
        return
    with open(PENDING_FILE, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    mode = manifest.get("mode", "article")
    item_id = manifest.get("item_id", "")
    article_url = manifest.get("article_url", "")
    caption_first_line = (manifest.get("caption") or "").splitlines()[0].strip() if manifest.get("caption") else ""
    item_title = manifest.get("title") or caption_first_line

    # 발행 직전 2차 중복 이력 체크 (ID / URL / 정규화 제목)
    state = load_state()
    if mode == "article":
        is_dup, reason = is_article_already_published(state, item_id, article_url, item_title)
        if is_dup:
            clear_pending_file()
            print(f"[SKIP] 발행 직전 중복 감지({reason}): {item_id} - {item_title}")
            print(NO_NEW_ARTICLES_MSG)
            return
    elif item_id in set(state.get("bigmatches", [])):
        clear_pending_file()
        print(f"[SKIP] 이미 발행된 빅매치입니다: {item_id}")
        print(NO_NEW_ARTICLES_MSG)
        return

    if dry_run:
        print(f"[DRY-RUN] 업로드 생략: {item_id} ({item_title})")
        return

    ig_user_id = os.environ.get("IG_USER_ID")
    ig_token = os.environ.get("IG_ACCESS_TOKEN")
    if not ig_user_id or not ig_token:
        print("[SKIP] IG_USER_ID 또는 IG_ACCESS_TOKEN이 없어 인스타 업로드를 건너뜁니다.")
        return

    # 실제 인스타그램 피드 최근 게시물과 3차 중복 대조 (이력 누락으로 인한 재발행 차단)
    existing_media_id = find_matching_live_ig_media(ig_user_id, ig_token, item_title, limit=12)
    if existing_media_id:
        print(f"[SKIP] 인스타그램 피드에 동일 기사 이미 존재(Media ID: {existing_media_id}) -> 이력 동기화 후 건너뜀")
        record_published(state, mode, item_id, article_url=article_url, title=item_title, media_id=existing_media_id)
        clear_pending_file()
        print(NO_NEW_ARTICLES_MSG)
        return

    # 안전장치: 본사이트 기사 HTML 및 3장 이미지 공개 URL 접근 + 최신 SHA-256 일치 검증 (최대 240초 대기)
    if not check_url_accessible(article_url, max_retries=16, interval_sec=15):
        print(f"[SKIP] 기사 공개 URL 접근 실패로 인스타 업로드를 건너뜁니다: {article_url}")
        return

    sha_list = manifest.get("image_sha256s") or [None] * len(manifest["image_urls"])
    for idx, url in enumerate(manifest["image_urls"]):
        exp_sha = sha_list[idx] if idx < len(sha_list) else None
        if not check_url_accessible(url, expected_sha256=exp_sha, max_retries=16, interval_sec=15):
            print(f"[SKIP] 최신 카드 이미지 공개 URL 반영 실패로 인스타 업로드를 건너뜁니다: {url}")
            return

    # 1단계: 자식 이미지 컨테이너 3개 생성
    child_ids = []
    for img_url in manifest["image_urls"]:
        res = graph_post(
            f"{ig_user_id}/media",
            {"image_url": img_url, "is_carousel_item": "true", "access_token": ig_token},
        )
        cid = res["id"]
        wait_container_finished(cid, ig_token)
        child_ids.append(cid)
        print(f"[IG] 자식 컨테이너 완료: {cid}")

    # 2단계: 부모 캐러셀 컨테이너 생성
    parent_res = graph_post(
        f"{ig_user_id}/media",
        {
            "media_type": "CAROUSEL",
            "children": ",".join(child_ids),
            "caption": strip_urls(manifest["caption"]),
            "access_token": ig_token,
        },
    )
    parent_id = parent_res["id"]
    wait_container_finished(parent_id, ig_token)
    print(f"[IG] 부모 캐러셀 컨테이너 완료: {parent_id}")

    # 3단계: 최종 게시 (Meta Graph API가 실제 게시 후 HTTP 403 등 오류를 반환하는 케이스까지 검증)
    media_id = ""
    try:
        pub_res = graph_post(
            f"{ig_user_id}/media_publish",
            {"creation_id": parent_id, "access_token": ig_token},
        )
        media_id = str(pub_res.get("id") or "")
        print(f"[IG] 최종 게시 완료! Media ID: {media_id}")
    except urllib.error.HTTPError as e:
        time.sleep(3)
        published_confirmed = False
        try:
            st = graph_get(parent_id, {"fields": "status_code", "access_token": ig_token})
            if st.get("status_code") == "PUBLISHED":
                published_confirmed = True
                print(f"[IG] media_publish HTTP {e.code} 응답 후 컨테이너 PUBLISHED 상태 확인됨!")
        except Exception:
            pass
        if not published_confirmed:
            live_id = find_matching_live_ig_media(ig_user_id, ig_token, item_title, limit=5)
            if live_id:
                published_confirmed = True
                media_id = str(live_id)
                print(f"[IG] media_publish HTTP {e.code} 응답 후 실제 피드 게시 확인됨 (Media ID: {media_id})")
        if not published_confirmed:
            raise

    # 상태 파일 즉시 기록 및 pending 정리 (ID / URL / 정규화 제목 모두 저장)
    record_published(state, mode, item_id, article_url=article_url, title=item_title, media_id=media_id)
    clear_pending_file()
    print(f"[OK] 발행 이력 저장 완료: {item_id} ({item_title})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["article", "bigmatch"], default="article")
    ap.add_argument("--step", choices=["prepare", "publish", "all"], default="all")
    ap.add_argument("--post-id", default=None, help="특정 기사 ID 지정 생성용 (예: post_1796258726_1)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    state = load_state()
    if args.step in ("prepare", "all"):
        if args.mode == "article":
            prepare_article(state, target_post_id=args.post_id)
        else:
            prepare_bigmatch(state)
    if args.step in ("publish", "all"):
        publish_pending(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
