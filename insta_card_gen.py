# insta_card_gen.py - 1080x1350 (4:5) 화보형 매거진 인스타그램 3장 캐러셀 카드뉴스 생성기
import io
import os
import urllib.request
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

CARD_W = 1080
CARD_H = 1350
OUT_DIR = os.path.join("assets", "insta_cards")
USER_AGENT = "CarIssueBot/1.0 (https://carissue.koo1000.com; shineoooh@gmail.com)"

# 브랜드 컬러
BG_DARK = (14, 14, 18)
MARVEL_RED = (226, 54, 54)
COMIC_YELLOW = (255, 212, 0)
WHITE = (255, 255, 255)
LIGHT_GRAY = (232, 232, 236)


def find_font(extrabold=True):
    local_dir = os.path.join("assets", "fonts")
    candidates = [
        os.path.join(local_dir, "Pretendard-ExtraBold.ttf" if extrabold else "Pretendard-Bold.ttf"),
        os.path.join(local_dir, "Pretendard-Bold.ttf"),
        "/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        r"C:\Windows\Fonts\malgunbd.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    return None


def load_font(size, extrabold=True):
    path = find_font(extrabold=extrabold)
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()


def measure_tracked_width(draw, text, font, tracking_ratio=-0.02):
    if not text:
        return 0
    tracking = int(font.size * tracking_ratio)
    total = 0
    for i, ch in enumerate(text):
        bb = draw.textbbox((0, 0), ch, font=font)
        total += (bb[2] - bb[0]) + (tracking if i < len(text) - 1 else 0)
    return max(0, total)


def draw_tracked_text(draw, pos, text, font, fill, tracking_ratio=-0.02, shadow=True, shadow_offset=4):
    x, y = pos
    tracking = int(font.size * tracking_ratio)
    cx = x
    for ch in text:
        if shadow:
            draw.text((cx + shadow_offset, y + shadow_offset), ch, font=font, fill=(0, 0, 0, 200))
        draw.text((cx, y), ch, font=font, fill=fill)
        bb = draw.textbbox((0, 0), ch, font=font)
        cx += (bb[2] - bb[0]) + tracking


def wrap_tracked_text(draw, text, font, max_width, max_lines=2, tracking_ratio=-0.02):
    text = " ".join((text or "").split())
    if not text:
        return []
    lines = []
    cur = ""
    for ch in text:
        test = cur + ch
        if measure_tracked_width(draw, test, font, tracking_ratio) <= max_width:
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


def fit_cover(img, target_w, target_h, zoom=1.0, anchor_x=0.5, anchor_y=0.5):
    w, h = img.size
    scale = max(target_w / w, target_h / h) * zoom
    nw, nh = int(w * scale), int(h * scale)
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    max_left = max(0, nw - target_w)
    max_top = max(0, nh - target_h)
    left = int(max_left * anchor_x)
    top = int(max_top * anchor_y)
    return resized.crop((left, top, left + target_w, top + target_h))


def apply_bottom_scrim(canvas, start_ratio=0.45, max_alpha=235):
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    start_y = int(CARD_H * start_ratio)
    span = CARD_H - start_y
    for y in range(start_y, CARD_H):
        t = (y - start_y) / max(1, span)
        alpha = int(min(max_alpha, max_alpha * (t ** 1.35)))
        gdraw.line([(0, y), (CARD_W, y)], fill=(10, 10, 14, alpha))
    return Image.alpha_composite(canvas, grad)


def apply_top_scrim(canvas, end_ratio=0.22, max_alpha=175):
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    end_y = int(CARD_H * end_ratio)
    for y in range(0, end_y):
        t = 1.0 - (y / max(1, end_y))
        alpha = int(max_alpha * (t ** 1.2))
        gdraw.line([(0, y), (CARD_W, y)], fill=(10, 10, 14, alpha))
    return Image.alpha_composite(canvas, grad)


def apply_vignette(canvas, strength=150):
    overlay = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    # 상·하단 및 좌·우 은은한 시네마틱 비네팅
    edge = 220
    for i in range(edge):
        a = int(strength * ((1 - i / edge) ** 1.6))
        odraw.line([(0, i), (CARD_W, i)], fill=(8, 8, 12, a))
        odraw.line([(0, CARD_H - 1 - i), (CARD_W, CARD_H - 1 - i)], fill=(8, 8, 12, a))
    return Image.alpha_composite(canvas, overlay)


def draw_top_left_brand(canvas, draw, badge_text=None):
    """좌측 상단 로고 + (옵션) 로고 바로 아래 뱃지 — 우측 상단 인스타 캐러셀 아이콘과 절대 겹치지 않음"""
    logo_path = os.path.join("assets", "logo.png")
    y_after_logo = 122
    if os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA")
            lh = 66
            lw = int(logo.width * (lh / logo.height))
            logo = logo.resize((lw, lh), Image.Resampling.LANCZOS)
            canvas.paste(logo, (52, 46), logo)
            y_after_logo = 46 + lh + 16
        except Exception:
            draw_tracked_text(draw, (52, 50), "CARISSUE", load_font(48, True), WHITE)
    else:
        draw_tracked_text(draw, (52, 50), "CARISSUE", load_font(48, True), WHITE)

    if badge_text:
        draw_pill_badge(draw, 52, y_after_logo, badge_text, bg=MARVEL_RED, fg=WHITE)


def draw_pill_badge(draw, x, y, text, bg=MARVEL_RED, fg=WHITE):
    font = load_font(26, True)
    tw = measure_tracked_width(draw, text, font)
    pad_x, pad_y = 22, 11
    bw = tw + pad_x * 2
    bh = 52
    draw.rounded_rectangle([x, y, x + bw, y + bh], radius=6, fill=bg)
    draw_tracked_text(draw, (x + pad_x, y + pad_y), text, font, fg, shadow=False)
    return bh


def get_fallback_bg():
    vs_default = os.path.join("assets", "vs", "bmw-g60-vs-benz-w214.jpg")
    if os.path.exists(vs_default):
        return Image.open(vs_default).convert("RGB")
    return Image.new("RGB", (CARD_W, CARD_H), BG_DARK)


def generate_article_cards(post_id, title, subtitle, category, thumb_src, summary_points, conclusion):
    """일반 기사 3장 화보형 매거진 카드뉴스 생성 (1080x1350 JPG)"""
    os.makedirs(OUT_DIR, exist_ok=True)
    out_paths = [
        os.path.join(OUT_DIR, f"{post_id}_1.jpg"),
        os.path.join(OUT_DIR, f"{post_id}_2.jpg"),
        os.path.join(OUT_DIR, f"{post_id}_3.jpg"),
    ]
    base_img = load_image_from_source(thumb_src) or get_fallback_bg()

    # ---------- 슬라이드 1: 표지 · 풀샷 (풀블리드 + 하단 그라데이션 + 2줄 대형 헤드라인) ----------
    s1 = fit_cover(base_img, CARD_W, CARD_H, zoom=1.0).convert("RGBA")
    s1 = apply_top_scrim(s1, end_ratio=0.20, max_alpha=170)
    s1 = apply_bottom_scrim(s1, start_ratio=0.42, max_alpha=240)
    d1 = ImageDraw.Draw(s1)
    draw_top_left_brand(s1, d1)

    f_title = load_font(70, extrabold=True)
    f_sub = load_font(34, extrabold=False)
    title_lines = wrap_tracked_text(d1, title, f_title, CARD_W - 112, max_lines=2)
    sub_lines = wrap_tracked_text(d1, subtitle, f_sub, CARD_W - 112, max_lines=1)

    # 헤드라인 바로 위에 카테고리 뱃지 배치 (우측 상단 캐러셀 아이콘과 간섭 0%)
    y_start = 860 if len(title_lines) == 2 else 930
    draw_pill_badge(d1, 56, y_start - 74, category or "DAILY AUTO NEWS", bg=MARVEL_RED, fg=WHITE)

    y_cur = y_start
    for line in title_lines:
        draw_tracked_text(d1, (56, y_cur), line, f_title, WHITE, shadow=True, shadow_offset=5)
        y_cur += 92

    if sub_lines:
        y_cur += 14
        draw_tracked_text(d1, (56, y_cur), sub_lines[0], f_sub, LIGHT_GRAY, shadow=True, shadow_offset=3)

    draw_tracked_text(d1, (56, CARD_H - 72), "SWIPE  ▸", load_font(26, True), COMIC_YELLOW, shadow=True, shadow_offset=2)
    s1.convert("RGB").save(out_paths[0], "JPEG", quality=94, optimize=True)

    # ---------- 슬라이드 2: 디테일 줌인 (1.6x 확대 크롭 + 45% 다크 오버레이 + 68px 핵심 팩트 1문장) ----------
    s2 = fit_cover(base_img, CARD_W, CARD_H, zoom=1.6, anchor_x=0.5, anchor_y=0.52).convert("RGBA")
    dark_overlay = Image.new("RGBA", (CARD_W, CARD_H), (10, 10, 14, 118))  # ~46% dark overlay
    s2 = Image.alpha_composite(s2, dark_overlay)
    s2 = apply_bottom_scrim(s2, start_ratio=0.55, max_alpha=190)
    d2 = ImageDraw.Draw(s2)
    draw_top_left_brand(s2, d2, badge_text="KEY FACT")

    fact_text = (summary_points[0] if summary_points else title) or title
    f_fact = load_font(68, extrabold=True)
    fact_lines = wrap_tracked_text(d2, fact_text, f_fact, CARD_W - 120, max_lines=3)

    # 화면 중앙 하단 화보 캡션 스타일 배치
    block_h = len(fact_lines) * 94
    fy = (CARD_H - block_h) // 2 + 40
    d2.rectangle([56, fy - 28, 176, fy - 18], fill=COMIC_YELLOW)
    for idx, line in enumerate(fact_lines):
        color = COMIC_YELLOW if idx == 0 else WHITE
        draw_tracked_text(d2, (56, fy), line, f_fact, color, shadow=True, shadow_offset=5)
        fy += 94

    draw_tracked_text(d2, (56, CARD_H - 72), "@carissuemag  |  carissue.koo1000.com", load_font(26, False), LIGHT_GRAY, shadow=True, shadow_offset=2)
    s2.convert("RGB").save(out_paths[1], "JPEG", quality=94, optimize=True)

    # ---------- 슬라이드 3: 와이드/시네마틱 크롭 (1.3x + 가우시안 블러 + 비네팅 + 글래스모피즘 CTA) ----------
    s3_bg = fit_cover(base_img, CARD_W, CARD_H, zoom=1.3, anchor_x=0.82, anchor_y=0.5)
    s3_bg = s3_bg.filter(ImageFilter.GaussianBlur(radius=10))
    s3 = s3_bg.convert("RGBA")
    s3 = Image.alpha_composite(s3, Image.new("RGBA", (CARD_W, CARD_H), (10, 10, 14, 105)))
    s3 = apply_vignette(s3, strength=165)
    d3 = ImageDraw.Draw(s3)
    draw_top_left_brand(s3, d3)

    # 중앙 반투명 글래스모피즘 프레임
    gx0, gy0, gx1, gy1 = 68, 420, CARD_W - 68, 960
    glass = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glass)
    g_draw.rounded_rectangle([gx0, gy0, gx1, gy1], radius=24, fill=(18, 18, 24, 178), outline=(255, 255, 255, 95), width=2)
    s3 = Image.alpha_composite(s3, glass)
    d3 = ImageDraw.Draw(s3)

    q_text = conclusion or "이 차, 당신의 선택은?"
    f_q = load_font(56, extrabold=True)
    q_lines = wrap_tracked_text(d3, q_text, f_q, (gx1 - gx0) - 96, max_lines=2)
    qy = gy0 + 82
    for ql in q_lines:
        tw = measure_tracked_width(d3, ql, f_q)
        draw_tracked_text(d3, ((CARD_W - tw) // 2, qy), ql, f_q, WHITE, shadow=True, shadow_offset=4)
        qy += 78

    # 심플 CTA 버튼
    cta_text = "프로필 링크(@carissuemag)에서 전체 비교 확인 ▸"
    f_cta = load_font(32, extrabold=True)
    btn_x0, btn_y0, btn_x1, btn_y1 = gx0 + 52, gy1 - 190, gx1 - 52, gy1 - 94
    d3.rounded_rectangle([btn_x0, btn_y0, btn_x1, btn_y1], radius=14, fill=MARVEL_RED)
    ctw = measure_tracked_width(d3, cta_text, f_cta)
    draw_tracked_text(d3, ((CARD_W - ctw) // 2, btn_y0 + 28), cta_text, f_cta, WHITE, shadow=False)

    url_text = "carissue.koo1000.com"
    f_url = load_font(28, extrabold=True)
    utw = measure_tracked_width(d3, url_text, f_url)
    draw_tracked_text(d3, ((CARD_W - utw) // 2, gy1 - 62), url_text, f_url, COMIC_YELLOW, shadow=False)

    s3.convert("RGB").save(out_paths[2], "JPEG", quality=94, optimize=True)
    return out_paths


def generate_bigmatch_cards(match_data, week_key, total_votes=0):
    """주간 빅매치 3장 화보형 카드뉴스 (슬라이드1: 16:9 원본 무손실 중앙 배치 + 블러 배경)"""
    os.makedirs(OUT_DIR, exist_ok=True)
    slug = f"bigmatch_{match_data['id']}_{week_key}"
    out_paths = [
        os.path.join(OUT_DIR, f"{slug}_1.jpg"),
        os.path.join(OUT_DIR, f"{slug}_2.jpg"),
        os.path.join(OUT_DIR, f"{slug}_3.jpg"),
    ]

    poster_path = os.path.join("assets", "vs", f"{match_data['id']}.jpg")
    base_img = load_image_from_source(poster_path) or get_fallback_bg()
    is_low_traffic = total_votes < 10

    # ---------- 슬라이드 1: 블러 어두운 배경 + 16:9 원본 포스터 중앙 무손실 배치 ----------
    blur_bg = fit_cover(base_img, CARD_W, CARD_H, zoom=1.15).filter(ImageFilter.GaussianBlur(radius=24))
    blur_bg = ImageEnhance.Brightness(blur_bg).enhance(0.38)
    s1 = blur_bg.convert("RGBA")
    d1 = ImageDraw.Draw(s1)
    draw_top_left_brand(s1, d1, badge_text="VOTING NOW OPEN" if is_low_traffic else "WEEKLY BIG MATCH")

    # 16:9 원본 이미지 무손실 중앙 배치 (양옆 차량 절대 안 잘림!)
    pw = CARD_W - 64
    ph = int(pw * (base_img.height / base_img.width))
    poster_fit = base_img.resize((pw, ph), Image.Resampling.LANCZOS)
    px = (CARD_W - pw) // 2
    py = 250
    d1.rectangle([px - 6, py - 6, px + pw + 6, py + ph + 6], fill=MARVEL_RED)
    s1.paste(poster_fit, (px, py))

    # 하단 대결 타이틀 & 투표 독려 카피
    headline = f"{match_data['title_a']} VS {match_data['title_b']}"
    sub_copy = "박빙 승부 진행 중! 당신의 선택은?" if is_low_traffic else f"총 {total_votes:,}명 참여 중! 실시간 득표율 확인"
    f_title = load_font(62, extrabold=True)
    f_sub = load_font(36, extrabold=True)
    ty = py + ph + 54
    for line in wrap_tracked_text(d1, headline, f_title, CARD_W - 112, max_lines=2):
        tw = measure_tracked_width(d1, line, f_title)
        draw_tracked_text(d1, ((CARD_W - tw) // 2, ty), line, f_title, WHITE, shadow=True, shadow_offset=4)
        ty += 82
    stw = measure_tracked_width(d1, sub_copy, f_sub)
    draw_tracked_text(d1, ((CARD_W - stw) // 2, ty + 18), sub_copy, f_sub, COMIC_YELLOW, shadow=True, shadow_offset=3)
    s1.convert("RGB").save(out_paths[0], "JPEG", quality=94, optimize=True)

    # ---------- 슬라이드 2: 1.6x 디테일 줌인 + 45% 다크 오버레이 + 68px 핵심 대결 팩트 ----------
    s2 = fit_cover(base_img, CARD_W, CARD_H, zoom=1.6, anchor_x=0.5, anchor_y=0.5).convert("RGBA")
    s2 = Image.alpha_composite(s2, Image.new("RGBA", (CARD_W, CARD_H), (10, 10, 14, 122)))
    d2 = ImageDraw.Draw(s2)
    draw_top_left_brand(s2, d2, badge_text="HEAD-TO-HEAD")

    highlight = f"{match_data['sub_a']} vs {match_data['sub_b']}"
    f_fact = load_font(68, extrabold=True)
    lines2 = wrap_tracked_text(d2, highlight, f_fact, CARD_W - 120, max_lines=3)
    fy = (CARD_H - len(lines2) * 94) // 2 + 20
    d2.rectangle([56, fy - 28, 180, fy - 18], fill=COMIC_YELLOW)
    for idx, line in enumerate(lines2):
        draw_tracked_text(d2, (56, fy), line, f_fact, COMIC_YELLOW if idx == 0 else WHITE, shadow=True, shadow_offset=5)
        fy += 94
    s2.convert("RGB").save(out_paths[1], "JPEG", quality=94, optimize=True)

    # ---------- 슬라이드 3: 1.3x 시네마틱 크롭 + 블러 + 글래스모피즘 CTA ----------
    s3_bg = fit_cover(base_img, CARD_W, CARD_H, zoom=1.3, anchor_x=0.2, anchor_y=0.5).filter(ImageFilter.GaussianBlur(radius=10))
    s3 = s3_bg.convert("RGBA")
    s3 = Image.alpha_composite(s3, Image.new("RGBA", (CARD_W, CARD_H), (10, 10, 14, 110)))
    s3 = apply_vignette(s3, strength=165)
    d3 = ImageDraw.Draw(s3)
    draw_top_left_brand(s3, d3)

    gx0, gy0, gx1, gy1 = 68, 420, CARD_W - 68, 960
    glass = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    ImageDraw.Draw(glass).rounded_rectangle([gx0, gy0, gx1, gy1], radius=24, fill=(18, 18, 24, 182), outline=(255, 255, 255, 95), width=2)
    s3 = Image.alpha_composite(s3, glass)
    d3 = ImageDraw.Draw(s3)

    q_text = "당신의 선택은?"
    f_q = load_font(66, extrabold=True)
    qtw = measure_tracked_width(d3, q_text, f_q)
    draw_tracked_text(d3, ((CARD_W - qtw) // 2, gy0 + 82), q_text, f_q, COMIC_YELLOW, shadow=True, shadow_offset=4)

    vs_sub = f"{match_data['short_a']}  VS  {match_data['short_b']}"
    f_vs = load_font(42, extrabold=True)
    vtw = measure_tracked_width(d3, vs_sub, f_vs)
    draw_tracked_text(d3, ((CARD_W - vtw) // 2, gy0 + 186), vs_sub, f_vs, WHITE, shadow=True, shadow_offset=3)

    cta_text = "프로필 링크(@carissuemag)에서 전체 비교 확인 ▸"
    f_cta = load_font(32, extrabold=True)
    btn_x0, btn_y0, btn_x1, btn_y1 = gx0 + 52, gy1 - 190, gx1 - 52, gy1 - 94
    d3.rounded_rectangle([btn_x0, btn_y0, btn_x1, btn_y1], radius=14, fill=MARVEL_RED)
    ctw = measure_tracked_width(d3, cta_text, f_cta)
    draw_tracked_text(d3, ((CARD_W - ctw) // 2, btn_y0 + 28), cta_text, f_cta, WHITE, shadow=False)

    url_text = "carissue.koo1000.com"
    f_url = load_font(28, extrabold=True)
    utw = measure_tracked_width(d3, url_text, f_url)
    draw_tracked_text(d3, ((CARD_W - utw) // 2, gy1 - 62), url_text, f_url, COMIC_YELLOW, shadow=False)

    s3.convert("RGB").save(out_paths[2], "JPEG", quality=94, optimize=True)
    return out_paths
