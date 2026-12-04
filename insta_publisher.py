# insta_publisher.py - CARISSUE 인스타그램(@carissuemag) 3장 캐러셀 자동 생성 및 Graph API v27.0 발행기
import argparse
import json
import os
import re
import time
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

CAPTION_PROFILE_CTA = "👉 자세한 제원·가격 비교는 프로필 링크(@carissuemag)에서 확인하세요!"


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"articles": [], "bigmatches": []}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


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


def _is_inside_excluded_container(tag):
    for parent in tag.parents:
        classes = parent.get("class") or []
        if any(c in EXCLUDED_CONTAINER_CLASSES for c in classes):
            return True
        if parent.name in ("header", "footer", "aside", "nav"):
            return True
    return False


def extract_article_images(soup, max_images=3):
    """기사 HTML에서 광고·아이콘·배너·라이벌위젯을 제외한 고해상도 차량 이미지 최대 3장 수집"""
    imgs = []
    seen_fps = set()

    def add_url(u):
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
        fp = get_img_fingerprint(u)
        if fp in seen_fps:
            return
        seen_fps.add(fp)
        imgs.append(u)

    # 1순위: 기사 대표 이미지
    feat = soup.select_one(".featured-img-wrap img")
    if feat:
        add_url(feat.get("src") or feat.get("data-src"))

    # 2순위: 기사 본문 figure.content-img 차량 이미지
    for img_tag in soup.select("figure.content-img img"):
        if len(imgs) >= max_images:
            break
        add_url(img_tag.get("data-src") or img_tag.get("src"))

    # 3순위: 기사 본문 내 일반 <img> (라이벌 위젯·광고·추천박스 철저히 제외)
    article_el = soup.find("article", class_="post-content") or soup.find("article")
    if article_el and len(imgs) < max_images:
        for img_tag in article_el.find_all("img"):
            if len(imgs) >= max_images:
                break
            if _is_inside_excluded_container(img_tag):
                continue
            add_url(img_tag.get("data-src") or img_tag.get("src"))

    # 4순위: JSON-LD NewsArticle.image 배열 (본문에 미노출된 추가 원문 사진 보강)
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
                        add_url(u)
            except Exception:
                pass

    # 5순위: og:image 메타 태그 폴백
    if len(imgs) < max_images:
        og_img = soup.find("meta", property="og:image")
        if og_img and og_img.get("content"):
            add_url(og_img["content"])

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
    images = extract_article_images(soup, max_images=3)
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

    return {
        "id": post_id,
        "title": h1.get_text(" ", strip=True),
        "subtitle": sub.get_text(" ", strip=True) if sub else "",
        "category": cat.get_text(" ", strip=True) if cat else "국내 이슈",
        "images": images,
        "sections": sections,
        "body": body_text,
        "article_url": f"{config.SITE_URL}/posts/{post_id}.html",
    }


def pick_next_unpublished_article(state, target_post_id=None):
    if not os.path.exists(config.POSTS_DIR):
        return None
    if target_post_id:
        fname = target_post_id if target_post_id.endswith(".html") else f"{target_post_id}.html"
        fpath = os.path.join(config.POSTS_DIR, fname)
        if not os.path.exists(fpath):
            print(f"[WARN] 지정된 기사 파일이 없습니다: {fpath}")
            return None
        return parse_article_html(fpath)

    published = set(state.get("articles", []))
    files = sorted(
        [f for f in os.listdir(config.POSTS_DIR) if f.startswith("post_") and f.endswith(".html")],
        reverse=True,
    )
    for fname in files:
        post_id = fname.replace(".html", "")
        if post_id in published:
            continue
        item = parse_article_html(os.path.join(config.POSTS_DIR, fname))
        if item:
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


def prepare_article(state, target_post_id=None):
    item = pick_next_unpublished_article(state, target_post_id=target_post_id)
    if not item:
        print("[INFO] 새로 발행할 미게시 기사가 없습니다.")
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
    manifest = {
        "mode": "article",
        "item_id": item["id"],
        "article_url": item["article_url"],
        "image_urls": [f"{config.SITE_URL}/{p.replace(os.sep, '/')}" for p in card_paths],
        "caption": caption,
    }
    os.makedirs(os.path.dirname(PENDING_FILE), exist_ok=True)
    with open(PENDING_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"[OK] 카드 3장 생성 완료: {card_paths}")
    return manifest


def prepare_bigmatch(state):
    if not os.path.exists("matches.json"):
        print("[WARN] matches.json이 없습니다.")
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
        print(f"[INFO] 이번 주 빅매치({item_id})는 이미 발행되었습니다.")
        return None

    # 실제 누적 투표수 확인 (정적 사이트 서버리스 환경 기본값 0 -> 10표 미만 방어 로직 자동 작동)
    total_votes = int(match_data.get("live_votes", 0))
    card_paths = insta_card_gen.generate_bigmatch_cards(match_data, week_key, total_votes=total_votes)
    is_low_traffic = total_votes < 10
    caption = build_bigmatch_caption(match_data, total_votes=total_votes)
    manifest = {
        "mode": "bigmatch",
        "item_id": item_id,
        "article_url": f"{config.SITE_URL}/rivals.html",
        "image_urls": [f"{config.SITE_URL}/{p.replace(os.sep, '/')}" for p in card_paths],
        "caption": caption,
    }
    os.makedirs(os.path.dirname(PENDING_FILE), exist_ok=True)
    with open(PENDING_FILE, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"[OK] 빅매치 카드 3장 생성 완료 (votes={total_votes}, low_traffic={is_low_traffic}): {card_paths}")
    return manifest


def check_url_accessible(url, max_retries=16, interval_sec=15):
    """Cloudflare Pages 빌드·배포 반영 지연을 고려해 최대 240초(15초 x 16회) GET + 캐시 우회 쿼리로 검증"""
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
                    resp.read(64)
                    print(f"[OK] 공개 URL 접근 확인 ({attempt}/{max_retries}): {url}")
                    return True
        except Exception as e:
            print(f"[WAIT] 공개 URL 반영 대기 ({attempt}/{max_retries}, {interval_sec}s 후 재시도): {url} -> {e}")
        if attempt < max_retries:
            time.sleep(interval_sec)
    return False


def graph_post(endpoint, params):
    data = urllib.parse.urlencode(params).encode("utf-8")
    req = urllib.request.Request(f"{GRAPH_BASE}/{endpoint}", data=data, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def graph_get(endpoint, params):
    qs = urllib.parse.urlencode(params)
    req = urllib.request.Request(f"{GRAPH_BASE}/{endpoint}?{qs}", method="GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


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
        print("[INFO] 대기 중인 발행 매니페스트가 없습니다.")
        return
    with open(PENDING_FILE, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    if dry_run:
        print(f"[DRY-RUN] 업로드 생략: {manifest['item_id']}")
        return

    ig_user_id = os.environ.get("IG_USER_ID")
    ig_token = os.environ.get("IG_ACCESS_TOKEN")
    if not ig_user_id or not ig_token:
        print("[SKIP] IG_USER_ID 또는 IG_ACCESS_TOKEN이 없어 인스타 업로드를 건너뜁니다.")
        return

    # 안전장치: 본사이트 기사 HTML 및 3장 이미지 공개 URL 접근 가능 여부 검증 (최대 240초 대기)
    for url in [manifest["article_url"]] + manifest["image_urls"]:
        if not check_url_accessible(url, max_retries=16, interval_sec=15):
            print(f"[SKIP] 공개 URL 접근 실패로 인스타 업로드를 건너뜁니다: {url}")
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

    # 3단계: 최종 게시
    pub_res = graph_post(
        f"{ig_user_id}/media_publish",
        {"creation_id": parent_id, "access_token": ig_token},
    )
    print(f"[IG] 최종 게시 완료! Media ID: {pub_res.get('id')}")

    # 상태 파일 기록 및 pending 정리
    state = load_state()
    bucket = "articles" if manifest["mode"] == "article" else "bigmatches"
    if manifest["item_id"] not in state[bucket]:
        state[bucket].append(manifest["item_id"])
    save_state(state)
    os.remove(PENDING_FILE)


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
