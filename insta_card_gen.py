# insta_card_gen.py - 1080x1350 (4:5) 인스타그램 3장 캐러셀 카드뉴스 생성기 (Pillow, 비용 0원)
import io
import os
import textwrap
import urllib.request
from PIL import Image, ImageDraw, ImageFont

CARD_W = 1080
CARD_H = 1350
OUT_DIR = os.path.join("assets", "insta_cards")
USER_AGENT = "CarIssueBot/1.0 (https://carissue.koo1000.com; shineoooh@gmail.com)"

# 컬러 시스템 (CARISSUE 다크 매거진 × 마블 레드/옐로우)
BG_DARK = (17, 17, 17)
BG_CARD = (28, 28, 32)
MARVEL_RED = (226, 54, 54)
COMIC_YELLOW = (255, 212, 0)
WHITE = (255, 255, 255)
LIGHT_GRAY = (210, 210, 215)
MUTED_GRAY = (150, 150, 160)


def find_korean_font(bold=True):
    candidates = [
        # Ubuntu / GitHub Actions (fonts-nanum / fonts-noto-cjk)
        "/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf" if bold else "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumBarunGothicBold.ttf" if bold else "/usr/share/fonts/truetype/nanum/NanumBarunGothic.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc" if bold else "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        # Windows local
        r"C:\Windows\Fonts\malgunbd.ttf" if bold else r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\gulim.ttc",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    return None


def load_font(size, bold=True):
    path = find_korean_font(bold=bold)
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


def wrap_korean_text(draw, text, font, max_width, max_lines=3):
    text = " ".join((text or "").split())
    if not text:
        return []
    lines = []
    cur = ""
    for ch in text:
        test = cur + ch
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur.strip())
            cur = ch
            if len(lines) >= max_lines:
                break
    if cur and len(lines) < max_lines:
        lines.append(cur.strip())
    if len(lines) == max_lines and len("".join(lines)) < len(text) - 2:
        lines[-1] = lines[-1][:-1] + "…"
    return lines


def load_image_from_source(src):
    if not src:
        return None
    try:
        if os.path.exists(src):
            return Image.open(src).convert("RGB")
        if src.startswith("/"):
            local_p = src.lstrip("/")
            if os.path.exists(local_p):
                return Image.open(local_p).convert("RGB")
        if src.startswith("http"):
            req = urllib.request.Request(src, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                return Image.open(io.BytesIO(resp.read())).convert("RGB")
    except Exception as e:
        print(f"[CardGen] 배경 이미지 로드 실패 ({src}): {e}")
    return None


def fit_cover(img, target_w, target_h):
    w, h = img.size
    scale = max(target_w / w, target_h / h)
    nw, nh = int(w * scale), int(h * scale)
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - target_w) // 2
    top = (nh - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def draw_brand_header(canvas, draw, badge_text="DAILY AUTO NEWS"):
    # 상단 CARISSUE 브랜드 바
    draw.rectangle([0, 0, CARD_W, 118], fill=(17, 17, 17, 235))
    draw.rectangle([0, 114, CARD_W, 120], fill=MARVEL_RED)

    logo_path = os.path.join("assets", "logo.png")
    if os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA")
            lh = 68
            lw = int(logo.width * (lh / logo.height))
            logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
            canvas.paste(logo, (48, 24), logo)
        except Exception:
            draw.text((48, 34), "CARISSUE", font=load_font(46, True), fill=WHITE)
    else:
        draw.text((48, 34), "CARISSUE", font=load_font(46, True), fill=WHITE)

    # 우측 카테고리 뱃지
    f_badge = load_font(24, True)
    bbox = draw.textbbox((0, 0), badge_text, font=f_badge)
    bw = bbox[2] - bbox[0] + 36
    bh = 46
    bx = CARD_W - bw - 48
    by = 36
    draw.rectangle([bx, by, bx + bw, by + bh], fill=MARVEL_RED)
    draw.text((bx + 18, by + 9), badge_text, font=f_badge, fill=WHITE)


def generate_article_cards(post_id, title, subtitle, category, thumb_src, summary_points, conclusion):
    """기사 3장 캐러셀 카드뉴스 생성 (1080x1350 JPG)"""
    os.makedirs(OUT_DIR, exist_ok=True)
    out_paths = [
        os.path.join(OUT_DIR, f"{post_id}_1.jpg"),
        os.path.join(OUT_DIR, f"{post_id}_2.jpg"),
        os.path.join(OUT_DIR, f"{post_id}_3.jpg"),
    ]

    # ---------- 슬라이드 1: 표지 (썸네일 배경 + 하단 다크 그라데이션 + 2줄 헤드라인 + 서브카피) ----------
    bg_img = load_image_from_source(thumb_src)
    if bg_img:
        s1 = fit_cover(bg_img, CARD_W, CARD_H).convert("RGBA")
    else:
        s1 = Image.new("RGBA", (CARD_W, CARD_H), BG_DARK + (255,))

    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for y in range(int(CARD_H * 0.42), CARD_H):
        ratio = (y - CARD_H * 0.42) / (CARD_H * 0.58)
        alpha = int(min(245, 255 * (ratio ** 1.25)))
        gdraw.line([(0, y), (CARD_W, y)], fill=(12, 12, 14, alpha))
    s1 = Image.alpha_composite(s1, grad)
    d1 = ImageDraw.Draw(s1)
    draw_brand_header(s1, d1, badge_text=category or "CARISSUE")

    # 헤드라인 (최대 2줄)
    f_title = load_font(62, True)
    f_sub = load_font(32, False)
    title_lines = wrap_korean_text(d1, title, f_title, CARD_W - 112, max_lines=2)
    sub_lines = wrap_korean_text(d1, subtitle, f_sub, CARD_W - 112, max_lines=2)

    y_cursor = 890
    d1.rectangle([56, y_cursor - 26, 176, y_cursor - 18], fill=COMIC_YELLOW)
    for line in title_lines:
        d1.text((56, y_cursor), line, font=f_title, fill=WHITE)
        y_cursor += 82

    y_cursor += 18
    for line in sub_lines:
        d1.text((56, y_cursor), line, font=f_sub, fill=LIGHT_GRAY)
        y_cursor += 46

    d1.text((56, CARD_H - 68), "SWIPE FOR 3-POINT SUMMARY  >>>", font=load_font(24, True), fill=COMIC_YELLOW)
    s1.convert("RGB").save(out_paths[0], "JPEG", quality=93, optimize=True)

    # ---------- 슬라이드 2: 핵심 3줄 요약 (01, 02, 03 다크 매거진 스타일) ----------
    s2 = Image.new("RGBA", (CARD_W, CARD_H), BG_DARK + (255,))
    d2 = ImageDraw.Draw(s2)
    draw_brand_header(s2, d2, badge_text="KEY SUMMARY")

    d2.text((56, 168), "핵심 3줄 요약", font=load_font(54, True), fill=WHITE)
    d2.rectangle([56, 240, 260, 248], fill=MARVEL_RED)

    points = (summary_points or [])[:3]
    while len(points) < 3:
        points.append("자세한 분석과 실구매 포인트는 CARISSUE 원문에서 확인하세요.")

    f_num = load_font(44, True)
    f_pt = load_font(34, True)
    box_y = 296
    for idx, pt in enumerate(points, start=1):
        d2.rectangle([56, box_y, CARD_W - 56, box_y + 280], fill=BG_CARD, outline=(60, 60, 68), width=2)
        d2.rectangle([56, box_y, 70, box_y + 280], fill=MARVEL_RED if idx % 2 == 1 else COMIC_YELLOW)
        d2.text((96, box_y + 26), f"0{idx}", font=f_num, fill=COMIC_YELLOW if idx % 2 == 1 else MARVEL_RED)
        wrapped = wrap_korean_text(d2, pt, f_pt, CARD_W - 190, max_lines=3)
        ty = box_y + 92
        for wl in wrapped:
            d2.text((96, ty), wl, font=f_pt, fill=WHITE)
            ty += 52
        box_y += 316

    d2.text((56, CARD_H - 64), "@carissuemag  |  carissue.koo1000.com", font=load_font(24, False), fill=MUTED_GRAY)
    s2.convert("RGB").save(out_paths[1], "JPEG", quality=93, optimize=True)

    # ---------- 슬라이드 3: 마무리 & 웹사이트 유입 유도 ----------
    s3 = Image.new("RGBA", (CARD_W, CARD_H), BG_DARK + (255,))
    d3 = ImageDraw.Draw(s3)
    draw_brand_header(s3, d3, badge_text="EDITOR'S PICK")

    d3.text((56, 220), "ONE-LINE CONCLUSION", font=load_font(28, True), fill=COMIC_YELLOW)
    d3.rectangle([56, 268, CARD_W - 56, 650], fill=BG_CARD, outline=MARVEL_RED, width=4)
    conc_lines = wrap_korean_text(d3, conclusion or title, load_font(46, True), CARD_W - 180, max_lines=4)
    cy = 320
    for cl in conc_lines:
        d3.text((96, cy), cl, font=load_font(46, True), fill=WHITE)
        cy += 72

    # CTA 박스
    d3.rectangle([56, 730, CARD_W - 56, 1080], fill=MARVEL_RED)
    cta_lines = wrap_korean_text(
        d3,
        "자세한 제원·가격 비교는 프로필 링크(@carissuemag)에서 확인하세요",
        load_font(42, True),
        CARD_W - 180,
        max_lines=3,
    )
    cty = 785
    for cl in cta_lines:
        d3.text((96, cty), cl, font=load_font(42, True), fill=WHITE)
        cty += 66

    d3.rectangle([96, 995, 560, 1050], fill=COMIC_YELLOW)
    d3.text((120, 1007), "carissue.koo1000.com", font=load_font(30, True), fill=BG_DARK)

    d3.text((56, CARD_H - 72), "CARISSUE — 자동차 라이벌 VS 아레나 & 데일리 오토 뉴스", font=load_font(24, False), fill=MUTED_GRAY)
    s3.convert("RGB").save(out_paths[2], "JPEG", quality=93, optimize=True)

    return out_paths


def generate_bigmatch_cards(match_data, week_key, total_votes=0):
    """주간 빅매치 3장 캐러셀 카드뉴스 생성 (10표 미만 시 투표 독려 테마 분기)"""
    os.makedirs(OUT_DIR, exist_ok=True)
    slug = f"bigmatch_{match_data['id']}_{week_key}"
    out_paths = [
        os.path.join(OUT_DIR, f"{slug}_1.jpg"),
        os.path.join(OUT_DIR, f"{slug}_2.jpg"),
        os.path.join(OUT_DIR, f"{slug}_3.jpg"),
    ]

    poster_path = os.path.join("assets", "vs", f"{match_data['id']}.jpg")
    is_low_traffic = total_votes < 10

    # 슬라이드 1: 마블 코믹스 VS 포스터 표지
    bg_img = load_image_from_source(poster_path)
    s1 = fit_cover(bg_img, CARD_W, CARD_H).convert("RGBA") if bg_img else Image.new("RGBA", (CARD_W, CARD_H), BG_DARK + (255,))
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    for y in range(int(CARD_H * 0.45), CARD_H):
        ratio = (y - CARD_H * 0.45) / (CARD_H * 0.55)
        gdraw.line([(0, y), (CARD_W, y)], fill=(12, 12, 14, int(min(245, 255 * ratio))))
    s1 = Image.alpha_composite(s1, grad)
    d1 = ImageDraw.Draw(s1)
    draw_brand_header(s1, d1, badge_text="VOTING NOW OPEN" if is_low_traffic else "WEEKLY BIG MATCH")

    headline = f"{match_data['title_a']} VS {match_data['title_b']}"
    sub_copy = (
        "박빙 승부 진행 중! 당신의 선택은?"
        if is_low_traffic
        else f"총 {total_votes:,}명 참여 중! 지금 실시간 득표율을 확인하세요."
    )
    y_cursor = 910
    for line in wrap_korean_text(d1, headline, load_font(60, True), CARD_W - 112, max_lines=2):
        d1.text((56, y_cursor), line, font=load_font(60, True), fill=WHITE)
        y_cursor += 80
    d1.text((56, y_cursor + 18), sub_copy, font=load_font(34, True), fill=COMIC_YELLOW)
    s1.convert("RGB").save(out_paths[0], "JPEG", quality=93, optimize=True)

    # 슬라이드 2: 핵심 대결 포인트
    s2 = Image.new("RGBA", (CARD_W, CARD_H), BG_DARK + (255,))
    d2 = ImageDraw.Draw(s2)
    draw_brand_header(s2, d2, badge_text="HEAD-TO-HEAD")
    d2.text((56, 168), "두 라이벌의 핵심 승부처", font=load_font(52, True), fill=WHITE)
    d2.rectangle([56, 240, 280, 248], fill=COMIC_YELLOW)

    cards = [
        (f"A. {match_data['short_a']}", match_data["sub_a"], MARVEL_RED),
        (f"B. {match_data['short_b']}", match_data["sub_b"], COMIC_YELLOW),
        (
            "VOTING NOW OPEN" if is_low_traffic else "LIVE VOTE STATUS",
            "박빙 승부 진행 중! 댓글과 프로필 링크에서 직접 한 표를 던져보세요."
            if is_low_traffic
            else f"{match_data['short_a']} {match_data['init_a']}% vs {match_data['short_b']} {match_data['init_b']}%",
            WHITE,
        ),
    ]
    by = 296
    for idx, (head, desc, accent) in enumerate(cards, start=1):
        d2.rectangle([56, by, CARD_W - 56, by + 280], fill=BG_CARD, outline=(60, 60, 68), width=2)
        d2.rectangle([56, by, 70, by + 280], fill=accent)
        d2.text((96, by + 32), head, font=load_font(40, True), fill=accent)
        ty = by + 104
        for wl in wrap_korean_text(d2, desc, load_font(34, True), CARD_W - 190, max_lines=3):
            d2.text((96, ty), wl, font=load_font(34, True), fill=WHITE)
            ty += 50
        by += 316

    s2.convert("RGB").save(out_paths[1], "JPEG", quality=93, optimize=True)

    # 슬라이드 3: 투표 참여 유도 CTA
    s3 = Image.new("RGBA", (CARD_W, CARD_H), BG_DARK + (255,))
    d3 = ImageDraw.Draw(s3)
    draw_brand_header(s3, d3, badge_text="VOTE NOW")
    d3.rectangle([56, 280, CARD_W - 56, 680], fill=BG_CARD, outline=COMIC_YELLOW, width=4)
    d3.text((96, 330), "당신의 드림카는 어느 쪽?", font=load_font(48, True), fill=COMIC_YELLOW)
    d3.text((96, 425), f"1) {match_data['title_a']}", font=load_font(42, True), fill=WHITE)
    d3.text((96, 495), f"2) {match_data['title_b']}", font=load_font(42, True), fill=WHITE)
    d3.text((96, 580), "댓글로 선택 이유를 남겨주세요!", font=load_font(30, False), fill=LIGHT_GRAY)

    d3.rectangle([56, 740, CARD_W - 56, 1080], fill=MARVEL_RED)
    cty = 795
    for cl in wrap_korean_text(
        d3,
        "실시간 투표 & 제원·실구매가 상세 비교는 프로필 링크(@carissuemag)에서 확인하세요",
        load_font(40, True),
        CARD_W - 180,
        max_lines=3,
    ):
        d3.text((96, cty), cl, font=load_font(40, True), fill=WHITE)
        cty += 64
    d3.rectangle([96, 995, 560, 1050], fill=COMIC_YELLOW)
    d3.text((120, 1007), "carissue.koo1000.com", font=load_font(30, True), fill=BG_DARK)
    s3.convert("RGB").save(out_paths[2], "JPEG", quality=93, optimize=True)

    return out_paths
