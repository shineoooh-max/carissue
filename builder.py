# builder.py - 설정(config)과 수집기(parser)를 받아 HTML 템플릿에 조립하는 경량 엔진
import os
import re
import time
import json
from html import escape
from urllib.parse import urlparse
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime
from bs4 import BeautifulSoup
import config
import parser
import generate_comic_vs

KST = timezone(timedelta(hours=9))


def get_now_kst_dt():
    return datetime.now(KST)


def get_now_kst():
    return get_now_kst_dt().strftime("%Y-%m-%d %H:%M")


def load_template(filename):
    path = os.path.join(config.TEMPLATES_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def load_matches():
    if os.path.exists("matches.json"):
        with open("matches.json", "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def get_weekly_rotation():
    matches = load_matches()
    if not matches:
        return None, []
    iso_year, iso_week, _ = get_now_kst_dt().isocalendar()
    idx = (iso_year * 53 + iso_week) % len(matches)
    weekly = matches[idx]
    others = [m for i, m in enumerate(matches) if i != idx]
    return weekly, others


def render_match_card_html(m, is_weekly=False):
    tag = "h1" if is_weekly else "h2"
    card_id = ' id="today-big-match"' if is_weekly else ""
    header_right = (
        '<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">'
        '<span class="meta-info" data-role="total">실시간 집계 중</span>'
        '<span class="weekly-badge">WEEKLY MATCH &middot; 매주 월요일 변경</span>'
        '</div>'
        if is_weekly
        else '<span class="meta-info" data-role="total">실시간 집계 중</span>'
    )
    kicker = "TODAY'S BIG MATCH" if is_weekly else m["category"]
    hot_tag = '<span class="comic-action-badge comic-hot-tag">HOT ISSUE!</span>' if is_weekly else ""
    return f"""
    <article{card_id} class="bigmatch-card" data-match-id="{m['storage_id']}" data-init-a="{m['init_a']}" data-init-b="{m['init_b']}">
        <div class="bigmatch-header">
            <span class="badge-red">{kicker}</span>
            {header_right}
        </div>
        <{tag} class="bigmatch-title">
            {m['title_a']} <span class="vs-red">VS</span> {m['title_b']}
        </{tag}>

        <div class="vs-poster-stage">
            <img class="vs-comic-poster" src="/assets/vs/{m['id']}.jpg?v=2" alt="{m['title_a']} vs {m['title_b']}" loading="lazy">
            <div class="vs-zone-left" data-choice="a" role="button" tabindex="0" aria-label="{m['short_a']}에 투표하기">
                <span class="vs-click-badge">CLICK TO VOTE!</span>
            </div>
            <div class="vs-zone-right" data-choice="b" role="button" tabindex="0" aria-label="{m['short_b']}에 투표하기">
                <span class="vs-click-badge">CLICK TO VOTE!</span>
            </div>
            {hot_tag}
            <span class="comic-action-badge comic-vs-burst">VS!</span>
        </div>

        <div class="vs-compact-btns">
            <button type="button" class="vs-pick-btn" data-choice="a">
                <span class="vs-pick-name">{m['short_a']}</span>
                <span class="vs-pick-sub">{m['sub_a']}</span>
            </button>
            <button type="button" class="vs-pick-btn" data-choice="b">
                <span class="vs-pick-name">{m['short_b']}</span>
                <span class="vs-pick-sub">{m['sub_b']}</span>
            </button>
        </div>

        <div class="vs-gauge-labels">
            <span class="vs-gauge-left-label" data-role="label-a">{m['short_a']} {m['init_a']}%</span>
            <span class="vs-gauge-right-label" data-role="label-b">{m['short_b']} {m['init_b']}%</span>
        </div>
        <div class="vs-gauge-track">
            <div class="vs-gauge-fill-a" data-role="bar-a"></div>
            <div class="vs-gauge-fill-b" data-role="bar-b"></div>
        </div>
        <a href="{m['review_url']}" class="vs-review-cta">[제원·실구매가 상세 비교 보기 &rarr;]</a>
    </article>
    """


def render_sidebar_widget():
    _, other_matches = get_weekly_rotation()
    mini_items = ""
    for m in other_matches:
        mini_items += f"""
        <div class="mini-rival-item" data-match-id="{m['storage_id']}" data-init-a="{m['init_a']}" data-init-b="{m['init_b']}">
            <div class="mini-rival-photo">
                <img class="vs-comic-poster" src="/assets/vs/{m['id']}.jpg?v=2" alt="{m['title_a']} vs {m['title_b']}" loading="lazy">
                <div class="vs-zone-left" data-choice="a" role="button" tabindex="0"></div>
                <div class="vs-zone-right" data-choice="b" role="button" tabindex="0"></div>
                <span class="comic-action-badge comic-vs-burst" style="font-size:13px; padding:2px 7px;">VS!</span>
            </div>
            <div class="mini-rival-name">{m['title_a']} vs {m['title_b']}</div>
            <div class="mini-rival-btns">
                <button type="button" class="mini-vote-btn" data-choice="a">{m['short_a']}</button>
                <button type="button" class="mini-vote-btn" data-choice="b">{m['short_b']}</button>
            </div>
            <div class="vs-gauge-track" style="height:9px;">
                <div class="vs-gauge-fill-a" data-role="bar-a"></div>
                <div class="vs-gauge-fill-b" data-role="bar-b"></div>
            </div>
        </div>
        """
    return f"""
    <div class="sticky-sidebar-inner">
        <div class="sidebar-ad-box">
            <ins class="adsbygoogle"
                 style="display:inline-block;width:300px;height:600px"
                 data-ad-client="{config.ADSENSE_CLIENT}"
                 data-ad-slot="{config.AD_SLOTS['sidebar']}"></ins>
            <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
        </div>
        <div class="sidebar-rival-widget">
            <div class="sidebar-rival-head">
                <span class="sidebar-rival-title">역대급 라이벌 투표전</span>
                <a href="/rivals.html" class="sidebar-rival-all">전체보기 &rarr;</a>
            </div>
            {mini_items}
        </div>
    </div>
    """


def load_history():
    if os.path.exists(config.HISTORY_FILE):
        with open(config.HISTORY_FILE, "r", encoding="utf-8") as f:
            return set(line.strip() for line in f if line.strip())
    return set()


def save_history(link):
    with open(config.HISTORY_FILE, "a", encoding="utf-8") as f:
        f.write(link.strip() + "\n")


def get_current_feeds():
    now = get_now_kst_dt()
    mode = (os.environ.get("FEED_MODE") or "auto").strip().lower()
    backup_evening = getattr(config, "FEEDS_EVENING_BACKUPS", [])

    if mode == "morning":
        print(f">>> [FEED_MODE=morning] 국내 기사 수집 시작 (현재 KST: {now.strftime('%Y-%m-%d %H:%M')})")
        return config.FEEDS_MORNING, [], "morning"
    if mode == "evening":
        print(f">>> [FEED_MODE=evening] 글로벌 기사 수집 시작 (현재 KST: {now.strftime('%Y-%m-%d %H:%M')})")
        return config.FEEDS_EVENING, backup_evening, "evening"
    if mode == "both":
        print(f">>> [FEED_MODE=both] 국내+글로벌 통합 기사 수집 시작 (현재 KST: {now.strftime('%Y-%m-%d %H:%M')})")
        return config.FEEDS_MORNING + config.FEEDS_EVENING, backup_evening, "both"

    if now.hour < 12:
        print(f">>> [KST 오전 자동] 국내 기사 수집 시작 (현재 KST: {now.strftime('%Y-%m-%d %H:%M')})")
        return config.FEEDS_MORNING, [], "morning"
    else:
        print(f">>> [KST 오후 자동] 글로벌 기사 수집 시작 (현재 KST: {now.strftime('%Y-%m-%d %H:%M')})")
        return config.FEEDS_EVENING, backup_evening, "evening"


def normalize_img_item(img_item):
    """딕셔너리({'url': ..., 'caption': ...})와 문자열 URL 모두 안전하게 정규화"""
    if isinstance(img_item, dict):
        return (img_item.get("url") or "").strip(), (img_item.get("caption") or "").strip()
    if isinstance(img_item, str):
        return img_item.strip(), ""
    return "", ""


def format_caption_credit(caption, source):
    """이미지 설명이 있으면 '설명 · 사진 - 언론사', 없으면 '사진 - 언론사' 반환"""
    safe_source = escape(source or config.SITE_NAME)
    if caption:
        return f"{escape(caption)} &middot; 사진 - {safe_source}"
    return f"사진 - {safe_source}"


def build_inline_rival_widget(title, body_text):
    text = f"{title} {body_text}".lower()
    if any(k in text for k in ("아이오닉", "테슬라", "모델y", "모델 y", "전기차", "ev")):
        match = {
            "id": "rival_ioniq5_vs_modely",
            "title": "아이오닉5 vs 테슬라 모델Y",
            "img_a": "/assets/vs/ioniq5.jpg",
            "img_b": "/assets/vs/model_y.jpg",
            "name_a": "아이오닉5",
            "name_b": "모델Y",
            "init_a": 45,
            "init_b": 55,
            "url": "/review/ioniq5-vs-modely.html",
        }
    elif any(k in text for k in ("제네시스", "gv70", "glc")):
        match = {
            "id": "rival_gv70_vs_glc",
            "title": "제네시스 GV70 vs 벤츠 GLC",
            "img_a": "/assets/vs/genesis_gv70.jpg",
            "img_b": "/assets/vs/benz_glc.jpg",
            "name_a": "GV70",
            "name_b": "GLC",
            "init_a": 52,
            "init_b": 48,
            "url": "/review/gv70-vs-glc-x254.html",
        }
    elif any(k in text for k in ("그랜저", "k8", "준대형")):
        match = {
            "id": "rival_grandeur_vs_k8",
            "title": "그랜저(GN7) vs 기아 K8",
            "img_a": "/assets/vs/grandeur_gn7.jpg",
            "img_b": "/assets/vs/kia_k8.jpg",
            "name_a": "그랜저",
            "name_b": "K8",
            "init_a": 57,
            "init_b": 43,
            "url": "/review/grandeur-gn7-vs-k8-gl3.html",
        }
    elif any(k in text for k in ("쏘렌토", "싼타페", "현대", "기아", "suv")):
        match = {
            "id": "rival_sorento_vs_santafe",
            "title": "쏘렌토(MQ4) vs 싼타페(MX5)",
            "img_a": "/assets/vs/sorento_mq4.jpg",
            "img_b": "/assets/vs/santafe_mx5.jpg",
            "name_a": "쏘렌토",
            "name_b": "싼타페",
            "init_a": 61,
            "init_b": 39,
            "url": "/review/sorento-mq4-vs-santafe-mx5.html",
        }
    else:
        match = {
            "id": "bigmatch_5series_vs_eclass",
            "title": "BMW 5시리즈(G60) vs 벤츠 E클래스(W214)",
            "img_a": "/assets/vs/bmw_g60.jpg",
            "img_b": "/assets/vs/benz_w214.jpg",
            "name_a": "BMW 5시리즈",
            "name_b": "벤츠 E클래스",
            "init_a": 54,
            "init_b": 46,
            "url": "/review/bmw-g60-vs-benz-w214.html",
        }

    return f"""
    <div class="inline-rival-card" data-match-id="{match['id']}" data-init-a="{match['init_a']}" data-init-b="{match['init_b']}">
        <div class="inline-rival-top">
            <span class="badge-red">RELATED RIVAL MINI MATCH</span>
            <span class="meta-info" data-role="total">실시간 집계 중</span>
        </div>
        <div class="inline-rival-grid">
            <div class="inline-rival-photo">
                <div class="vs-photo-left" data-choice="a" role="button" tabindex="0">
                    <img src="{match['img_a']}" alt="{match['name_a']}" loading="lazy">
                </div>
                <div class="vs-photo-right" data-choice="b" role="button" tabindex="0">
                    <img src="{match['img_b']}" alt="{match['name_b']}" loading="lazy">
                </div>
                <div class="vs-speed-overlay"></div>
                <div class="vs-diagonal-slash"></div>
                <span class="comic-action-badge comic-vs-burst" style="font-size:13px; padding:2px 7px;">VS!</span>
            </div>
            <div>
                <div class="inline-rival-title">{match['title']}</div>
                <div class="mini-rival-btns">
                    <button type="button" class="mini-vote-btn" data-choice="a">{match['name_a']}</button>
                    <button type="button" class="mini-vote-btn" data-choice="b">{match['name_b']}</button>
                </div>
                <div class="vs-gauge-track" style="height:10px;">
                    <div class="vs-gauge-fill-a" data-role="bar-a"></div>
                    <div class="vs-gauge-fill-b" data-role="bar-b"></div>
                </div>
                <a href="{match['url']}" class="inline-rival-link">[전체 라이벌전 · 상세 비교 보기 &rarr;]</a>
            </div>
        </div>
    </div>
    """


def build_google_preferred_banner():
    domain = urlparse(config.SITE_URL).netloc or "carissue.koo1000.com"
    pref_url = f"https://www.google.com/preferences/source?q={domain}"
    return f"""
    <div class="google-pref-wrap" style="display:flex; flex-wrap:wrap; align-items:center; gap:12px; padding:14px 16px; margin:0 0 24px 0; border-top:1px solid #e5e7eb; border-bottom:1px solid #e5e7eb; background:#fafafa;">
        <a href="{pref_url}" target="_blank" rel="noopener noreferrer" style="display:inline-flex; align-items:center; gap:8px; padding:8px 16px; background:#ffffff; border:1px solid #dadce0; border-radius:999px; text-decoration:none; color:#1a73e8; font-size:13px; font-weight:700; box-shadow:0 1px 2px rgba(0,0,0,0.04);">
            <svg width="16" height="16" viewBox="0 0 24 24" aria-hidden="true">
                <path fill="#4285F4" d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17Z"/>
                <path fill="#34A853" d="M12 24c3.3 0 6.08-1.09 8.1-2.96l-3.88-3.05c-1.1.74-2.51 1.18-4.22 1.18-3.24 0-5.99-2.19-6.97-5.13H1.02v3.14C3.05 21.2 7.24 24 12 24Z"/>
                <path fill="#FBBC05" d="M5.03 14.04c-.25-.74-.39-1.54-.39-2.36 0-.82.14-1.62.39-2.36V6.18H1.02C.37 7.47 0 8.93 0 10.48s.37 3.01 1.02 4.3l4.01-3.14Z"/>
                <path fill="#EA4335" d="M12 4.75c1.79 0 3.41.62 4.68 1.82l3.51-3.51C18.07 1.19 15.3 0 12 0 7.24 0 3.05 2.8 1.02 6.82l4.01 3.14c.98-2.94 3.73-5.21 6.97-5.21Z"/>
            </svg>
            <span>구글 검색 선호 출처로 추가</span>
        </a>
        <span style="font-size:13px; color:#5f6368; line-height:1.4;">Google 검색과 디스커버에서 CARISSUE 기사를 더 자주 볼 수 있습니다.</span>
    </div>
    """

KEY_SENTENCE_HINT = re.compile(r"(?:\d[\d,\.]*\s*(?:만\s*원|달러|마력|PS|hp|kW|kWh|km|초|인치|%|년형)|핵심|경쟁|출시|공개|강점|차별화|전망|결론)")


def strip_mark_tags(html_text):
    return re.sub(r"</?mark>", "", html_text or "")


def highlight_best_sentence_in_paragraph(p_html):
    """문단에서 25~90자 길이의 가장 핵심적인 문장 1개 전체를 <mark>로 감싸기"""
    if not p_html or "<a " in p_html:
        return p_html, False
    # 이미 25자 이상 문장 단위 <mark>가 있으면 유지
    existing = re.findall(r"<mark>(.*?)</mark>", p_html)
    if any(len(x.strip()) >= 25 for x in existing):
        return p_html, True

    clean = strip_mark_tags(p_html)
    # 한국어 문장 분리 (마침표/물음표/느낌표 뒤 공백 기준)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if not sentences:
        return clean, False

    candidates = [s for s in sentences if 25 <= len(s) <= 95 and "<" not in s and ">" not in s]
    if not candidates:
        candidates = [s for s in sentences if 20 <= len(s) <= 115 and "<" not in s and ">" not in s]
    if not candidates:
        return clean, False

    # 수치·가격·핵심 키워드가 포함된 문장을 최우선 선택, 없으면 첫 문장 선택
    best = next((s for s in candidates if KEY_SENTENCE_HINT.search(s)), candidates[0])
    idx = clean.find(best)
    if idx == -1:
        return clean, False
    highlighted = clean[:idx] + f"<mark>{best}</mark>" + clean[idx + len(best):]
    return highlighted, True


def parse_markdown_to_html(generated_md, fallback_title, images, source="CARISSUE"):
    # Gemini가 생성한 한국어 이미지 캡션 블록 분리 및 반영
    cap_match = re.search(r"\[IMG_CAPTIONS\](.*?)\[/IMG_CAPTIONS\]", generated_md, flags=re.DOTALL)
    if cap_match:
        for cap_line in cap_match.group(1).strip().splitlines():
            m = re.match(r"^\s*(\d+)\s*:\s*(.+)$", cap_line.strip())
            if m:
                c_idx = int(m.group(1))
                ko_cap = m.group(2).strip()
                if 0 <= c_idx < len(images) and isinstance(images[c_idx], dict) and ko_cap:
                    images[c_idx]["caption"] = ko_cap
        generated_md = re.sub(r"\[IMG_CAPTIONS\].*?\[/IMG_CAPTIONS\]", "", generated_md, flags=re.DOTALL).strip()

    lines = generated_md.split("\n")
    post_title = fallback_title
    subtitle = ""
    summary_points = []
    body_blocks = []  # ("h3", text) 또는 ("p", text) 튜플 저장
    title_found = False

    cur_p = []

    def flush_paragraph():
        nonlocal cur_p
        if cur_p:
            body_blocks.append(("p", " ".join(cur_p).strip()))
            cur_p = []

    for line in lines:
        s_line = line.strip()
        if s_line.startswith("# ") and not title_found:
            post_title = s_line[2:].strip()
            title_found = True
        elif s_line.startswith("## ") and not subtitle:
            subtitle = s_line[3:].strip()
        elif s_line.startswith("### "):
            flush_paragraph()
            pt = s_line[4:].strip()
            if pt:
                if len(pt) <= 35:
                    if len(summary_points) < 4:
                        summary_points.append(pt)
                    body_blocks.append(("h3", pt))
                else:
                    body_blocks.append(("p", pt))
        elif s_line.startswith("#"):
            flush_paragraph()
            pt = s_line.lstrip("#").strip()
            if pt:
                if len(pt) <= 35:
                    if len(summary_points) < 4:
                        summary_points.append(pt)
                    body_blocks.append(("h3", pt))
                else:
                    body_blocks.append(("p", pt))
        elif s_line == "":
            flush_paragraph()
        else:
            cur_p.append(s_line)

    flush_paragraph()

    # 왼쪽 빨간 세로줄 핵심 요약 박스 HTML 생성 (메인 이미지 위로 배치하기 위해 별도 보관)
    summary_box_html = ""
    if summary_points:
        summary_items_html = "".join(f"<div class='summary-line'>{pt}</div>" for pt in summary_points[:4])
        summary_box_html = f"""
        <div class="article-summary-box" style="margin: 0 0 22px 0;">
            {summary_items_html}
        </div>
        """

    content_html_parts = []

    def make_ad_block():
        return f"""
        <div class="ad-in-article">
            <ins class="adsbygoogle"
                 style="display:block; text-align:center;"
                 data-ad-layout="in-article"
                 data-ad-format="fluid"
                 data-ad-client="{config.ADSENSE_CLIENT}"
                 data-ad-slot="{config.AD_SLOTS['in_article']}"></ins>
            <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
        </div>
        """

    def make_content_img_block(img_item):
        img_url, img_caption = normalize_img_item(img_item)
        alt_text = escape(img_caption if img_caption else post_title)
        caption_credit = format_caption_credit(img_caption, source)
        return f"""
        <figure class="content-img" style="margin: 24px 0 12px 0;">
            <img src="{img_url}" alt="{alt_text}" referrerpolicy="no-referrer" loading="lazy" onerror="this.closest('.content-img').style.display='none';">
            <figcaption style="font-size: 12px; color: #6b7280; text-align: right; margin-top: 6px; line-height: 1.4;">{caption_credit}</figcaption>
        </figure>
        """

    # 유효한 실제 크롤링 이미지 필터링 (images[0]은 상단 대표이미지, images[1:]는 본문 추가 이미지)
    valid_imgs = [
        img for img in images
        if normalize_img_item(img)[0] and "/assets/logo.png" not in normalize_img_item(img)[0]
    ]
    extra_imgs = valid_imgs[1:]
    extra_img_idx = 0

    total_p_count = sum(1 for b_type, _ in body_blocks if b_type == "p")
    p_counter = 0
    ad_counter = 0
    max_in_article_ads = 2

    # 세 템포(3문단)마다 [추가 이미지 + 설명·출처 캡션] + 그 바로 아래 [중간광고] 세트 배치
    section_highlighted = False
    for b_type, b_text in body_blocks:
        if b_type == "h3":
            section_highlighted = False
            content_html_parts.append(f"<h3>{b_text}</h3>")
            continue

        clean_p = re.sub(r"\*\*(.*?)\*\*", r"\1", b_text)
        if not section_highlighted:
            clean_p, did_mark = highlight_best_sentence_in_paragraph(clean_p)
            if did_mark:
                section_highlighted = True
        else:
            clean_p = strip_mark_tags(clean_p)
        content_html_parts.append(f"<p>{clean_p}</p>")
        p_counter += 1

        # 마지막 문단 직후에는 배치 생략 (하단 광고와 겹침 방지)
        if p_counter >= total_p_count:
            continue

        if p_counter % 3 == 0:
            if extra_img_idx < len(extra_imgs):
                content_html_parts.append(make_content_img_block(extra_imgs[extra_img_idx]))
                extra_img_idx += 1
            if ad_counter < max_in_article_ads:
                content_html_parts.append(make_ad_block())
                ad_counter += 1

    if extra_img_idx < len(extra_imgs) and len(content_html_parts) > 1:
        content_html_parts.insert(-1, make_content_img_block(extra_imgs[extra_img_idx]))

    return post_title, subtitle, summary_box_html, "\n".join(content_html_parts)


def format_iso_kst(date_str, fallback_iso=None):
    """'YYYY-MM-DD HH:MM' 또는 ISO 문자열을 타임존 포함 ISO-8601(+09:00)로 정규화"""
    if fallback_iso and "T" in str(fallback_iso):
        return str(fallback_iso)
    s = (date_str or "").strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})(?::(\d{2}))?", s)
    if m:
        sec = m.group(3) or "00"
        return f"{m.group(1)}T{m.group(2)}:{sec}+09:00"
    m_date = re.match(r"^(\d{4}-\d{2}-\d{2})$", s)
    if m_date:
        return f"{m_date.group(1)}T09:00:00+09:00"
    return get_now_kst_dt().isoformat(timespec="seconds")


def format_rfc822_kst(iso_str):
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=KST)
        return format_datetime(dt)
    except Exception:
        return format_datetime(get_now_kst_dt())


def build_article_page(item_data, all_posts, article_tpl):
    post_id = item_data["id"]
    title = item_data["title"]
    subtitle = item_data.get("subtitle", "")
    images = item_data.get("images", [])

    normalized_imgs = [
        normalize_img_item(img) for img in images
        if normalize_img_item(img)[0] and "/assets/logo.png" not in normalize_img_item(img)[0]
    ]
    valid_img_urls = [u for u, _ in normalized_imgs]
    featured_img, featured_caption = normalized_imgs[0] if normalized_imgs else ("", "")

    date_str = item_data.get("date", get_now_kst())
    iso_published = format_iso_kst(date_str, item_data.get("iso_date"))
    category = item_data.get("category", "국내 이슈")
    source = item_data.get("source", config.SITE_NAME)
    summary_box_html = item_data.get("summary_box_html", "")
    article_url = f"{config.SITE_URL}/posts/{post_id}.html"

    schema_ld = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": article_url
        },
        "headline": title,
        "description": subtitle or title,
        "image": valid_img_urls if valid_img_urls else [f"{config.SITE_URL}/assets/logo.png"],
        "datePublished": iso_published,
        "dateModified": iso_published,
        "inLanguage": "ko-KR",
        "author": [{"@type": "Organization", "name": config.SITE_NAME, "url": config.SITE_URL}],
        "publisher": {
            "@type": "Organization",
            "name": config.SITE_NAME,
            "logo": {"@type": "ImageObject", "url": f"{config.SITE_URL}/assets/logo.png"}
        }
    }

    related_html = ""
    for r in [p for p in all_posts if p["id"] != post_id][:6]:
        r_imgs = [
            normalize_img_item(i)[0] for i in r.get("images", [])
            if normalize_img_item(i)[0] and "/assets/logo.png" not in normalize_img_item(i)[0]
        ]
        r_img = r_imgs[0] if r_imgs else "/assets/logo.png"
        related_html += f"""
        <a href="/posts/{r['id']}.html" class="rel-card">
            <div class="rel-thumb"><img src="{r_img}" alt="{escape(r['title'])}" referrerpolicy="no-referrer" loading="lazy"></div>
            <div class="rel-title">{r['title']}</div>
        </a>
        """

    subtitle_html = f'<div class="post-sub">{subtitle}</div>' if subtitle else ""
    copyright_html = f"""
    <div class="copyright-notice">
        ※ 본 기사는 각 언론사({source} 등)의 공식 보도자료 및 외신 브리핑을 바탕으로 CARISSUE 편집국의 분석을 더해 재구성되었으며, 대표 이미지의 저작권은 해당 원문 출처에 있습니다.
    </div>
    """

    html = article_tpl
    if not featured_img:
        html = re.sub(r'<div class="featured-img-wrap">.*?</div>', "", html, flags=re.DOTALL)
    else:
        # 대표 메인 이미지 하단에 '{이미지 설명} · 출처 - {source}' 캡션 추가 + 요약 목차를 메인 이미지 바로 위로 배치
        featured_credit = format_caption_credit(featured_caption, source)
        caption_tag = f'<div class="featured-caption" style="font-size: 12px; color: #6b7280; text-align: right; margin-top: 6px; line-height: 1.4;">{featured_credit}</div>'
        html = re.sub(
            r'(<div class="featured-img-wrap">.*?)(</div>)',
            rf'{summary_box_html}\n\1{caption_tag}\2',
            html,
            count=1,
            flags=re.DOTALL
        )
        summary_box_html = ""

    # 구글 선호 출처 배너 결합 (대표 이미지가 없는 기사라면 요약 목차도 함께 상단 결합)
    raw_content_html = item_data.get("content_html", "")
    # 본문 중간 첫 번째 수동 광고 바로 아래에 관련 브랜드 라이벌 미니 매치 삽입
    if "inline-rival-card" not in raw_content_html:
        inline_rival_html = build_inline_rival_widget(title, raw_content_html)
        ad_pattern = re.compile(r'(<div class="ad-in-article"[^>]*>.*?</div>)', re.DOTALL)
        if ad_pattern.search(raw_content_html):
            raw_content_html = ad_pattern.sub(r'\1\n' + inline_rival_html, raw_content_html, count=1)
        else:
            raw_content_html = raw_content_html + "\n" + inline_rival_html
    prefix_blocks = [summary_box_html] if summary_box_html else []
    if "google-pref-wrap" not in raw_content_html:
        prefix_blocks.append(build_google_preferred_banner())
    prefix_blocks.append(raw_content_html)
    full_article_content = "\n".join(b for b in prefix_blocks if b)

    replacements = {
        "{{SITE_HEADER}}": load_template("header.html"),
        "{{SITE_FOOTER}}": load_template("footer.html"),
        "{{SIDEBAR_WIDGET_HTML}}": render_sidebar_widget(),
        "{{SITE_URL}}": config.SITE_URL,
        "{{ADSENSE_CLIENT}}": config.ADSENSE_CLIENT,
        "{{AD_SLOT_BOTTOM}}": config.AD_SLOTS["bottom"],
        "{{AD_SLOT_MULTIPLEX}}": config.AD_SLOTS["multiplex"],
        "{{AD_SLOT_SIDEBAR}}": config.AD_SLOTS["sidebar"],
        "{{POST_ID}}": post_id,
        "{{POST_TITLE}}": title,
        "{{POST_TITLE_ATTR}}": escape(title, quote=True),
        "{{POST_SUBTITLE}}": subtitle or title,
        "{{POST_SUBTITLE_ATTR}}": escape(subtitle or title, quote=True),
        "{{POST_SUBTITLE_HTML}}": subtitle_html,
        "{{POST_CATEGORY}}": category,
        "{{POST_DATE}}": date_str,
        "{{POST_AUTHOR}}": item_data.get("author", "CARISSUE 편집국"),
        "{{FEATURED_IMG}}": featured_img if featured_img else f"{config.SITE_URL}/assets/logo.png",
        "{{ARTICLE_CONTENT}}": full_article_content,
        "{{COPYRIGHT_NOTICE}}": copyright_html,
        "{{RELATED_POSTS_HTML}}": related_html,
        "{{SCHEMA_JSON_LD}}": json.dumps(schema_ld, ensure_ascii=False, indent=2),
    }

    for marker, val in replacements.items():
        html = html.replace(marker, val)

    file_path = os.path.join(config.POSTS_DIR, f"{post_id}.html")
    with open(file_path, "w", encoding="utf-8") as f:
        f.write(html)


def build_index_page(posts, index_tpl):
    if not posts:
        return

    def get_thumb(p):
        imgs = p.get("images", [])
        if imgs and len(imgs) > 0:
            u, _ = normalize_img_item(imgs[0])
            if u:
                return u
        return "/assets/logo.png"

    top_headlines = posts[:3]
    main_feed_posts = posts[:20]
    archive_posts = posts[20:]

    top_headlines_html = ""
    if top_headlines:
        lead = top_headlines[0]
        top_headlines_html += f"""
        <a href="/posts/{lead['id']}.html" class="headline-top-card">
            <div class="headline-top-thumb">
                <img src="{get_thumb(lead)}" alt="{escape(lead['title'])}" referrerpolicy="no-referrer">
            </div>
            <div class="headline-top-body">
                <div><span class="badge-red">{lead.get('category', '국내 이슈')}</span></div>
                <h3>{lead['title']}</h3>
                <p class="headline-top-sub">{lead.get('subtitle', '')}</p>
                <span class="meta-info">{lead.get('date', '')}</span>
            </div>
        </a>
        """
        sub_rows = ""
        for hp in top_headlines[1:3]:
            sub_rows += f"""
            <a href="/posts/{hp['id']}.html" class="headline-row">
                <div class="headline-thumb">
                    <img src="{get_thumb(hp)}" alt="{escape(hp['title'])}" referrerpolicy="no-referrer" loading="lazy">
                </div>
                <div class="headline-body">
                    <span class="badge-red">{hp.get('category', '국내 이슈')}</span>
                    <h3>{hp['title']}</h3>
                    <p class="headline-sub-desc">{hp.get('subtitle', '')}</p>
                    <span class="meta-info">{hp.get('date', '')}</span>
                </div>
            </a>
            """
        if sub_rows:
            top_headlines_html += f'<div class="headline-sub-list">{sub_rows}</div>'

    feed_list_html = ""
    for lp in main_feed_posts:
        feed_list_html += f"""
        <a href="/posts/{lp['id']}.html" class="feed-item">
            <div class="feed-thumb">
                <img src="{get_thumb(lp)}" alt="{escape(lp['title'])}" referrerpolicy="no-referrer" loading="lazy">
            </div>
            <div class="feed-content">
                <span class="badge-red">{lp.get('category', '국내 이슈')}</span>
                <h4>{lp['title']}</h4>
                <p class="feed-desc">{lp.get('subtitle', '')}</p>
                <span class="meta-info">{lp.get('date', '')}</span>
            </div>
        </a>
        """

    archive_feed_html = ""
    if archive_posts:
        archive_rows = ""
        for ap in archive_posts:
            archive_rows += f"""
            <a href="/posts/{ap['id']}.html" class="archive-link-row">
                <span>{ap['title']}</span>
                <span class="meta-info">{ap.get('date', '')}</span>
            </a>
            """
        archive_feed_html = f"""
        <details class="archive-accordion">
            <summary>
                <span>지난 뉴스 더보기 ({len(archive_posts)}건)</span>
                <span>&#9660;</span>
            </summary>
            <div class="archive-list">
                {archive_rows}
            </div>
        </details>
        """

    weekly_match, _ = get_weekly_rotation()
    weekly_bigmatch_html = render_match_card_html(weekly_match, is_weekly=True) if weekly_match else ""

    html = index_tpl
    replacements = {
        "{{SITE_HEADER}}": load_template("header.html"),
        "{{SITE_FOOTER}}": load_template("footer.html"),
        "{{SIDEBAR_WIDGET_HTML}}": render_sidebar_widget(),
        "{{SITE_URL}}": config.SITE_URL,
        "{{ADSENSE_CLIENT}}": config.ADSENSE_CLIENT,
        "{{AD_SLOT_BOTTOM}}": config.AD_SLOTS["bottom"],
        "{{AD_SLOT_SIDEBAR}}": config.AD_SLOTS["sidebar"],
        "{{WEEKLY_BIGMATCH_HTML}}": weekly_bigmatch_html,
        "{{TOP_HEADLINES_HTML}}": top_headlines_html,
        "{{FEED_LIST_HTML}}": feed_list_html,
        "{{ARCHIVE_FEED_HTML}}": archive_feed_html,
    }

    for marker, val in replacements.items():
        html = html.replace(marker, val)

    with open(config.INDEX_PATH, "w", encoding="utf-8") as f:
        f.write(html)


def build_rivals_page():
    rivals_tpl_path = os.path.join(config.TEMPLATES_DIR, "rivals.html")
    if not os.path.exists(rivals_tpl_path):
        return
    _, other_matches = get_weekly_rotation()
    rivals_grid_html = "\n".join(render_match_card_html(m, is_weekly=False) for m in other_matches)
    html = load_template("rivals.html")
    replacements = {
        "{{SITE_HEADER}}": load_template("header.html"),
        "{{SITE_FOOTER}}": load_template("footer.html"),
        "{{SIDEBAR_WIDGET_HTML}}": render_sidebar_widget(),
        "{{SITE_URL}}": config.SITE_URL,
        "{{ADSENSE_CLIENT}}": config.ADSENSE_CLIENT,
        "{{AD_SLOT_BOTTOM}}": config.AD_SLOTS["bottom"],
        "{{RIVALS_GRID_HTML}}": rivals_grid_html,
    }
    for marker, val in replacements.items():
        html = html.replace(marker, val)
    with open("rivals.html", "w", encoding="utf-8") as f:
        f.write(html)


def build_review_pages(all_posts):
    header_html = load_template("header.html")
    footer_html = load_template("footer.html")
    sidebar_html = render_sidebar_widget()

    # 1. /review.html 아카이브 페이지
    review_tpl_path = os.path.join(config.TEMPLATES_DIR, "review.html")
    if os.path.exists(review_tpl_path):
        html = load_template("review.html")
        for marker, val in {
            "{{SITE_HEADER}}": header_html,
            "{{SITE_FOOTER}}": footer_html,
            "{{SIDEBAR_WIDGET_HTML}}": sidebar_html,
            "{{SITE_URL}}": config.SITE_URL,
            "{{ADSENSE_CLIENT}}": config.ADSENSE_CLIENT,
        }.items():
            html = html.replace(marker, val)
        with open("review.html", "w", encoding="utf-8") as f:
            f.write(html)

    # 2. 상세 비교 리뷰 페이지 일괄 생성
    review_details = [
        ("review_bmw_vs_benz.html", "bmw-g60-vs-benz-w214.html"),
        ("review_sorento_vs_santafe.html", "sorento-mq4-vs-santafe-mx5.html"),
        ("review_grandeur_vs_k8.html", "grandeur-gn7-vs-k8-gl3.html"),
        ("review_gv70_vs_glc.html", "gv70-vs-glc-x254.html"),
        ("review_ioniq5_vs_modely.html", "ioniq5-vs-modely.html"),
    ]
    os.makedirs("review", exist_ok=True)
    related_html = ""
    for r in all_posts[:6]:
        r_imgs = [
            normalize_img_item(i)[0] for i in r.get("images", [])
            if normalize_img_item(i)[0] and "/assets/logo.png" not in normalize_img_item(i)[0]
        ]
        r_img = r_imgs[0] if r_imgs else "/assets/logo.png"
        related_html += f"""
        <a href="/posts/{r['id']}.html" class="rel-card">
            <div class="rel-thumb"><img src="{r_img}" alt="{escape(r['title'])}" referrerpolicy="no-referrer" loading="lazy"></div>
            <div class="rel-title">{r['title']}</div>
        </a>
        """
    for tpl_name, out_name in review_details:
        detail_tpl_path = os.path.join(config.TEMPLATES_DIR, tpl_name)
        if not os.path.exists(detail_tpl_path):
            continue
        html = load_template(tpl_name)
        for marker, val in {
            "{{SITE_HEADER}}": header_html,
            "{{SITE_FOOTER}}": footer_html,
            "{{SIDEBAR_WIDGET_HTML}}": sidebar_html,
            "{{SITE_URL}}": config.SITE_URL,
            "{{ADSENSE_CLIENT}}": config.ADSENSE_CLIENT,
            "{{AD_SLOT_IN_ARTICLE}}": config.AD_SLOTS["in_article"],
            "{{AD_SLOT_BOTTOM}}": config.AD_SLOTS["bottom"],
            "{{RELATED_NEWS_HTML}}": related_html,
        }.items():
            html = html.replace(marker, val)
        with open(os.path.join("review", out_name), "w", encoding="utf-8") as f:
            f.write(html)


def update_sitemap(posts):
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    static_pages = [
        ("", "1.0"),
        ("rivals.html", "0.9"),
        ("review.html", "0.9"),
        ("review/bmw-g60-vs-benz-w214.html", "0.9"),
        ("review/sorento-mq4-vs-santafe-mx5.html", "0.9"),
        ("review/grandeur-gn7-vs-k8-gl3.html", "0.9"),
        ("review/gv70-vs-glc-x254.html", "0.9"),
        ("review/ioniq5-vs-modely.html", "0.9"),
        ("about.html", "0.7"),
        ("privacy.html", "0.5"),
        ("terms.html", "0.5"),
    ]
    urls_xml = ""
    for path, prio in static_pages:
        loc = f"{config.SITE_URL}/{path}" if path else f"{config.SITE_URL}/"
        urls_xml += f"""  <url>
    <loc>{loc}</loc>
    <lastmod>{now_iso}</lastmod>
    <priority>{prio}</priority>
  </url>
"""

    for p in posts:
        p_iso = p.get("iso_date", now_iso)[:10]
        urls_xml += f"""  <url>
    <loc>{config.SITE_URL}/posts/{p['id']}.html</loc>
    <lastmod>{p_iso}</lastmod>
    <priority>0.8</priority>
  </url>
"""

    sitemap_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{urls_xml}</urlset>
"""
    with open(config.SITEMAP_PATH, "w", encoding="utf-8") as f:
        f.write(sitemap_content)


def update_rss(posts):
    now_rfc = format_datetime(get_now_kst_dt())
    items_xml = ""
    for p in posts[:50]:
        p_url = f"{config.SITE_URL}/posts/{p['id']}.html"
        p_title = (p.get("title") or p["id"]).replace("]]>", "]]&gt;")
        p_desc = (p.get("subtitle") or p_title).replace("]]>", "]]&gt;")
        p_iso = format_iso_kst(p.get("date", ""), p.get("iso_date"))
        p_pub = format_rfc822_kst(p_iso)
        items_xml += f"""  <item>
    <title><![CDATA[{p_title}]]></title>
    <link>{p_url}</link>
    <description><![CDATA[{p_desc}]]></description>
    <pubDate>{p_pub}</pubDate>
    <guid isPermaLink="true">{p_url}</guid>
  </item>
"""
    rss_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>CARISSUE</title>
  <link>{config.SITE_URL}/</link>
  <description>글로벌 및 국내 자동차 전문 매거진 카이슈(CARISSUE)</description>
  <language>ko</language>
  <pubDate>{now_rfc}</pubDate>
  <lastBuildDate>{now_rfc}</lastBuildDate>
  <atom:link href="{config.SITE_URL}/rss.xml" rel="self" type="application/rss+xml" />
{items_xml}</channel>
</rss>
"""
    with open("rss.xml", "w", encoding="utf-8") as f:
        f.write(rss_content)


def scan_existing_posts(exclude_ids):
    existing_posts = []
    if not os.path.exists(config.POSTS_DIR):
        return existing_posts

    for fname in sorted(os.listdir(config.POSTS_DIR), reverse=True):
        if not (fname.endswith(".html") and fname.startswith("post_")):
            continue
        pid = fname.replace(".html", "")
        if pid in exclude_ids:
            continue

        fpath = os.path.join(config.POSTS_DIR, fname)
        try:
            with open(fpath, "r", encoding="utf-8") as hf:
                raw_html = hf.read()
                h_soup = BeautifulSoup(raw_html, "html.parser")

                rec_title, rec_sub, rec_date = "", "", ""
                rec_images = []
                schema_script = h_soup.find("script", type="application/ld+json")
                if schema_script and schema_script.string:
                    try:
                        s_data = json.loads(schema_script.string.strip())
                        rec_title = s_data.get("headline", "")
                        rec_sub = s_data.get("description", "")
                        s_img = s_data.get("image", [])
                        if isinstance(s_img, list):
                            rec_images = [i for i in s_img if i]
                        elif isinstance(s_img, str) and s_img:
                            rec_images = [s_img]
                        if "datePublished" in s_data:
                            rec_date = s_data["datePublished"][:16].replace("T", " ")
                    except Exception:
                        pass

                if not rec_title:
                    h1 = h_soup.find("h1")
                    rec_title = h1.get_text().strip() if h1 else pid

                if not rec_images:
                    og_img = h_soup.find("meta", property="og:image")
                    if og_img and og_img.get("content"):
                        rec_images = [og_img["content"].strip()]
                if not rec_images:
                    rec_images = ["/assets/logo.png"]

                if not rec_date:
                    m = re.search(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}", raw_html)
                    rec_date = m.group(0) if m else get_now_kst()

                rec_cat = "글로벌 뉴스"
                cat_el = h_soup.find(class_=re.compile(r"post-cat|category|badge"))
                if cat_el and "국내" in cat_el.get_text():
                    rec_cat = "국내 이슈"

                # 기존 HTML 하단 저작권 문구에서 원문 언론사명 추출 및 보존
                rec_source = config.SITE_NAME
                src_match = re.search(r"각 언론사\((.+?)\s*등\)의", raw_html)
                if src_match and src_match.group(1).strip():
                    rec_source = src_match.group(1).strip()

                rec_author = "CARISSUE 편집국"
                author_match = re.search(r"발행:\s*[^|<]+\|\s*([^<]+)", raw_html)
                if author_match and author_match.group(1).strip():
                    rec_author = author_match.group(1).strip()

                article_el = h_soup.find("article", class_="post-content") or h_soup.find("article")
                cleaned_body_parts = []
                in_article_ad_count = 0
                section_highlighted = False
                if article_el:
                    for child in article_el.children:
                        tag_name = getattr(child, "name", None)
                        if tag_name in ["h1", "h2", "h3", "h4"]:
                            t = child.get_text().strip()
                            if not t:
                                continue
                            if len(t) > 45:
                                cleaned_body_parts.append(f"<p>{t}</p>")
                            else:
                                section_highlighted = False
                                cleaned_body_parts.append(f"<h3>{t}</h3>")
                        elif tag_name == "p":
                            t_html = strip_mark_tags(child.decode_contents().strip())
                            if t_html:
                                if not section_highlighted:
                                    t_html, did_mark = highlight_best_sentence_in_paragraph(t_html)
                                    if did_mark:
                                        section_highlighted = True
                                cleaned_body_parts.append(f"<p>{t_html}</p>")
                        elif tag_name in ["div", "figure"] and "content-img" in child.get("class", []):
                            cleaned_body_parts.append(str(child))
                        elif tag_name == "div" and "ad-in-article" in child.get("class", []):
                            if in_article_ad_count < 2:
                                in_article_ad_count += 1
                                cleaned_body_parts.append(f"""
        <div class="ad-in-article">
            <ins class="adsbygoogle"
                 style="display:block; text-align:center;"
                 data-ad-layout="in-article"
                 data-ad-format="fluid"
                 data-ad-client="{config.ADSENSE_CLIENT}"
                 data-ad-slot="{config.AD_SLOTS['in_article']}"></ins>
            <script>(adsbygoogle = window.adsbygoogle || []).push({{}});</script>
        </div>
        """)

                existing_posts.append({
                    "id": pid,
                    "title": rec_title,
                    "subtitle": rec_sub,
                    "category": rec_cat,
                    "source": rec_source,
                    "author": rec_author,
                    "date": rec_date,
                    "iso_date": format_iso_kst(rec_date),
                    "images": rec_images,
                    "summary_box_html": "",
                    "content_html": "\n".join(cleaned_body_parts)
                })
        except Exception as err:
            print(f"기존 기사 파싱 예외 ({fname}): {err}")

    return existing_posts


def collect_and_publish_for_feed(f_conf, target_count, history_set, api_key, new_articles, dry_run=False):
    """단일 피드에서 후보 수집·본문 크롤링·기사 생성을 수행하고 상세 통계를 반환"""
    summary = {
        "source": f_conf["name"],
        "category": f_conf["category"],
        "target": target_count,
        "rss_raw": 0,
        "rss_dup": 0,
        "rss_nolink": 0,
        "rss_new": 0,
        "crawl_skipped_short": 0,
        "crawl_errors": 0,
        "candidates_ok": 0,
        "selected": 0,
        "generated": 0,
        "notes": [],
    }
    if target_count <= 0:
        summary["notes"].append("target_count=0 (비활성)")
        return summary

    candidate_conf = {**f_conf, "target_count": max(target_count * 4, 4)}
    try:
        items, rss_stats = parser.fetch_feed_items(candidate_conf, history_set, return_stats=True)
        summary["rss_raw"] = rss_stats["raw_entries"]
        summary["rss_dup"] = rss_stats["skipped_duplicate"]
        summary["rss_nolink"] = rss_stats["skipped_no_link"]
        summary["rss_new"] = rss_stats["collected"]
        if rss_stats["errors"]:
            summary["notes"].extend(rss_stats["errors"])
    except Exception as e:
        summary["notes"].append(f"RSS 예외: {e}")
        print(f"[{f_conf['name']}] RSS 처리 중 예외 발생(다음 소스로 계속 진행): {e}")
        return summary

    candidates = []
    for item in items:
        try:
            print(f"  [후보 크롤링] ({f_conf['name']}) {item['title']}")
            raw_text, images = parser.extract_article_details(
                item["link"], item["feed_img"], item.get("feed_desc", "")
            )
            if not raw_text or len(raw_text) < 80:
                summary["crawl_skipped_short"] += 1
                print(f"    -> [제외: 본문 부족 ({len(raw_text or '')}자 < 80자)] {item['link']}")
                continue
            candidates.append((item, raw_text, images))
        except Exception as e:
            summary["crawl_errors"] += 1
            print(f"    -> [제외: 본문 크롤링 예외] {item['link']} -> {e}")

    summary["candidates_ok"] = len(candidates)
    candidates.sort(key=lambda x: len(x[2]), reverse=True)
    selected_candidates = candidates[:target_count]
    summary["selected"] = len(selected_candidates)

    for item, raw_text, images in selected_candidates:
        if dry_run:
            print(
                f"  [DRY-RUN 선정] ({item['source']}) {item['title']} "
                f"(본문 {len(raw_text)}자, 이미지 {len(images)}장) -> {item['link']}"
            )
            summary["generated"] += 1
            continue

        try:
            print(f"\n[기사 생성] 선정 기사 ({item['source']}, 이미지 {len(images)}장): {item['title']}")
            generated_md = parser.generate_article_content(
                api_key, item["source"], item["category"], item["title"], raw_text, images
            )
            if not generated_md:
                summary["notes"].append(f"Gemini 생성 실패: {item['title'][:30]}")
                continue

            post_title, subtitle, summary_box_html, content_html = parse_markdown_to_html(
                generated_md, item["title"], images, item["source"]
            )

            post_id = f"post_{int(time.time())}_{len(new_articles)}"
            now_dt = get_now_kst_dt()

            new_articles.append({
                "id": post_id,
                "title": post_title,
                "subtitle": subtitle,
                "category": item["category"],
                "source": item["source"],
                "date": now_dt.strftime("%Y-%m-%d %H:%M"),
                "iso_date": now_dt.isoformat(timespec="seconds"),
                "images": images,
                "summary_box_html": summary_box_html,
                "content_html": content_html
            })
            history_set.add(item["link"].strip())
            save_history(item["link"])
            summary["generated"] += 1
            time.sleep(2)
        except Exception as e:
            summary["notes"].append(f"기사 생성 예외: {e}")
            print(f"[{f_conf['name']}] 기사 생성 예외(다음 후보로 계속 진행): {e}")

    return summary


def main():
    design_only = os.environ.get("DESIGN_ONLY", "false").lower() == "true"
    dry_run = os.environ.get("DRY_RUN", "false").lower() == "true"

    os.makedirs(config.POSTS_DIR, exist_ok=True)
    if not dry_run:
        generate_comic_vs.ensure_all_comic_vs_images()
    article_tpl = load_template("article.html")
    index_tpl = load_template("index.html")
    new_articles = []
    source_summaries = []

    if not design_only:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key and not dry_run:
            raise ValueError("GEMINI_API_KEY environment variable is missing.")

        history_set = load_history()
        feeds, backup_feeds, resolved_mode = get_current_feeds()

        global_target_total = sum(
            f.get("target_count", 0) for f in feeds if f.get("category") == "글로벌 뉴스"
        )
        global_generated_total = 0

        for f_conf in feeds:
            target_count = f_conf.get("target_count", 0)
            if target_count <= 0:
                continue
            s = collect_and_publish_for_feed(
                f_conf, target_count, history_set, api_key, new_articles, dry_run=dry_run
            )
            source_summaries.append(s)
            if f_conf.get("category") == "글로벌 뉴스":
                global_generated_total += s["generated"]

        # 글로벌 1차 소스 중 실패/부족분이 생기면 백업 글로벌 RSS 풀에서 자동 보충
        if backup_feeds and global_generated_total < global_target_total:
            shortfall = global_target_total - global_generated_total
            print(f"\n>>> [글로벌 백업 페일오버 발동] 부족분 {shortfall}건을 백업 글로벌 RSS 풀에서 보충합니다.")
            for b_conf in backup_feeds:
                if shortfall <= 0:
                    break
                take = min(shortfall, max(1, b_conf.get("target_count", 1)))
                bs = collect_and_publish_for_feed(
                    b_conf, take, history_set, api_key, new_articles, dry_run=dry_run
                )
                source_summaries.append(bs)
                global_generated_total += bs["generated"]
                shortfall = global_target_total - global_generated_total

        print("\n========== [수집 파이프라인 디버그 요약] ==========")
        print(f"실행 모드: {resolved_mode} | DRY_RUN={dry_run} | 최종 생성: {sum(s['generated'] for s in source_summaries)}건")
        for s in source_summaries:
            note_str = f" | 비고: {'; '.join(s['notes'][:2])}" if s["notes"] else ""
            print(
                f" - {s['source']} ({s['category']}): "
                f"RSS 원본 {s['rss_raw']}건 / 중복제외 {s['rss_dup']}건 / 링크누락 {s['rss_nolink']}건 / "
                f"본문부족·오류 {s['crawl_skipped_short'] + s['crawl_errors']}건 / "
                f"유효후보 {s['candidates_ok']}건 -> 최종선정 {s['selected']}건 (생성 {s['generated']}/{s['target']}건){note_str}"
            )
        print("=================================================\n")

        if dry_run:
            print(">>> [DRY-RUN 완료] 파일 수정 및 HTML 빌드를 생략하고 종료합니다.")
            return
    else:
        print(">>> [디자인 전용 모드] AI 기사 생성을 건너뛰고 기존 기사 전체에 새 디자인을 일괄 적용합니다. (토큰 소모 0원)")

    new_ids = {na["id"] for na in new_articles}
    existing_posts = scan_existing_posts(new_ids)
    all_posts = new_articles + existing_posts
    all_posts.sort(key=lambda x: x.get("id", ""), reverse=True)

    print(f"\n>>> [스캔 완료] 총 기사 수: {len(all_posts)}개 (신규: {len(new_articles)}개, 기존 복원: {len(existing_posts)}개)")

    target_build_posts = all_posts if design_only else new_articles
    for p in target_build_posts:
        if p.get("content_html"):
            build_article_page(p, all_posts, article_tpl)

    build_index_page(all_posts, index_tpl)
    build_rivals_page()
    build_review_pages(all_posts)
    update_sitemap(all_posts)
    update_rss(all_posts)
    print(">>> [완료] 새 템플릿 기반 전체 페이지, sitemap.xml 및 rss.xml 빌드가 완료되었습니다.")


if __name__ == "__main__":
    main()
