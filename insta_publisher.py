# insta_publisher.py - CARISSUE 인스타그램(@carissuemag) 3장 캐러셀 자동 생성 및 Graph API v27.0 발행기
import argparse
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from bs4 import BeautifulSoup
import config
import insta_card_gen

KST = timezone(timedelta(hours=9))
STATE_FILE = os.path.join("data", "insta_published.json")
PENDING_FILE = os.path.join("data", "insta_pending.json")
GRAPH_BASE = "https://graph.facebook.com/v27.0"
USER_AGENT = "CarIssueBot/1.0 (https://carissue.koo1000.com; shineoooh@gmail.com)"


def load_state():
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"articles": [], "bigmatches": []}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def extract_summary_with_gemini(title, body_text):
    """Gemini API로 핵심 3줄 요약, 1줄 결론, 해시태그 5~8개 추출 (실패 시 안전 폴백)"""
    api_key = os.environ.get("GEMINI_API_KEY")
    fallback_points = [p.strip()[:90] for p in body_text.split("\n") if len(p.strip()) > 25][:3]
    fallback = {
        "points": fallback_points or [title],
        "conclusion": title,
        "hashtags": ["#CARISSUE", "#자동차뉴스", "#신차소식", "#자동차매거진", "#드라이브", "#카스타그램"],
    }
    if not api_key:
        return fallback

    prompt = f"""
다음 자동차 기사를 인스타그램 3장 카드뉴스용 JSON으로 요약하세요.
반드시 순수 JSON 객체만 출력하세요.
형식:
{{
  "points": ["핵심 포인트 1 (45자 이내)", "핵심 포인트 2 (45자 이내)", "핵심 포인트 3 (45자 이내)"],
  "conclusion": "한 줄 핵심 결론 (50자 이내)",
  "hashtags": ["#해시태그1", "#해시태그2", "#해시태그3", "#해시태그4", "#해시태그5", "#해시태그6"]
}}

제목: {title}
본문:
{body_text[:2500]}
"""
    try:
        from google import genai
        client = genai.Client(api_key=api_key, http_options={"timeout": 45000})
        interaction = client.interactions.create(model=config.GEMINI_MODEL, input=prompt)
        raw = interaction.output_text.strip()
        m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if m:
            parsed = json.loads(m.group(0))
            if isinstance(parsed.get("points"), list) and len(parsed["points"]) >= 3:
                return {
                    "points": [str(x).strip() for x in parsed["points"][:3]],
                    "conclusion": str(parsed.get("conclusion") or title).strip(),
                    "hashtags": [str(x).strip() for x in parsed.get("hashtags", fallback["hashtags"])[:8]],
                }
    except Exception as e:
        print(f"[Gemini 요약 폴백] {e}")
    return fallback


BLOCKED_IMG_KEYWORDS = (
    "logo", "icon", "banner", "btn", "favicon", "avatar", "ad_",
    "blank", "placeholder", "spinner", "pixel", "sprite", "sns", "share",
)


def extract_article_images(soup, max_images=3):
    """기사 HTML에서 광고·아이콘·배너를 제외한 고해상도 차량 이미지 최대 3장 수집"""
    imgs = []
    seen = set()

    def add_url(u):
        if not u:
            return
        u = u.strip()
        if not u or u.startswith("data:") or u in seen:
            return
        low = u.lower()
        if any(k in low for k in BLOCKED_IMG_KEYWORDS):
            return
        if low.endswith((".svg", ".gif")):
            return
        seen.add(u)
        imgs.append(u)

    og_img = soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        add_url(og_img["content"])

    feat = soup.select_one(".featured-img-wrap img")
    if feat and feat.get("src"):
        add_url(feat["src"])

    for img_tag in soup.select("article.post-content img, figure.content-img img"):
        if len(imgs) >= max_images:
            break
        src = img_tag.get("src") or img_tag.get("data-src")
        add_url(src)

    return imgs[:max_images]


def pick_next_unpublished_article(state):
    published = set(state.get("articles", []))
    if not os.path.exists(config.POSTS_DIR):
        return None
    files = sorted(
        [f for f in os.listdir(config.POSTS_DIR) if f.startswith("post_") and f.endswith(".html")],
        reverse=True,
    )
    for fname in files:
        post_id = fname.replace(".html", "")
        if post_id in published:
            continue
        fpath = os.path.join(config.POSTS_DIR, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f.read(), "html.parser")
        h1 = soup.find("h1", class_="post-title") or soup.find("h1")
        sub = soup.find("div", class_="post-sub")
        cat = soup.find("span", class_="badge-red")
        images = extract_article_images(soup, max_images=3)
        article_el = soup.find("article", class_="post-content") or soup.find("article")
        body_text = "\n".join(p.get_text().strip() for p in (article_el.find_all("p") if article_el else []) if p.get_text().strip())
        if not h1 or not body_text:
            continue
        return {
            "id": post_id,
            "title": h1.get_text().strip(),
            "subtitle": sub.get_text().strip() if sub else "",
            "category": cat.get_text().strip() if cat else "국내 이슈",
            "images": images,
            "body": body_text,
            "article_url": f"{config.SITE_URL}/posts/{post_id}.html",
        }
    return None


def prepare_article(state):
    item = pick_next_unpublished_article(state)
    if not item:
        print("[INFO] 새로 발행할 미게시 기사가 없습니다.")
        return None
    print(f"[PREPARE] 기사 카드뉴스 생성: {item['id']} - {item['title']} (수집 이미지 {len(item['images'])}장)")
    summary = extract_summary_with_gemini(item["title"], item["body"])
    card_paths = insta_card_gen.generate_article_cards(
        item["id"],
        item["title"],
        item["subtitle"],
        item["category"],
        item["images"],
        summary["points"],
        summary["conclusion"],
    )
    hashtags_str = " ".join(summary["hashtags"])
    caption = (
        f"{item['title']}\n\n"
        f"01. {summary['points'][0]}\n"
        f"02. {summary['points'][1]}\n"
        f"03. {summary['points'][2]}\n\n"
        f"👉 자세한 제원·가격 비교는 프로필 링크(@carissuemag)에서 확인하세요!\n\n"
        f"{hashtags_str}"
    )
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
        f"👉 자세한 제원·가격 비교는 프로필 링크(@carissuemag)에서 확인하세요!\n\n"
        f"#CARISSUE #자동차라이벌전 #빅매치투표 #{match_data['short_a'].replace(' ', '')} #{match_data['short_b'].replace(' ', '')} #카스타그램"
    )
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


def check_url_accessible(url, max_wait_sec=90):
    deadline = time.time() + max_wait_sec
    while time.time() < deadline:
        try:
            req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                if 200 <= resp.status < 300:
                    return True
        except Exception:
            pass
        time.sleep(8)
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

    # 안전장치: 본사이트 기사 HTML 및 3장 이미지 공개 URL 접근 가능 여부 검증
    for url in [manifest["article_url"]] + manifest["image_urls"]:
        if not check_url_accessible(url, max_wait_sec=90):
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
            "caption": manifest["caption"],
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
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    state = load_state()
    if args.step in ("prepare", "all"):
        if args.mode == "article":
            prepare_article(state)
        else:
            prepare_bigmatch(state)
    if args.step in ("publish", "all"):
        publish_pending(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
