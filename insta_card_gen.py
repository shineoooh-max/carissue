# insta_card_gen.py - 1080x1350 (4:5) 고급 에디토리얼 자동차 매거진 3장 캐러셀 카드뉴스 생성기
import io
import os
import urllib.request
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

CARD_W = 1080
CARD_H = 1350
LEFT_PAD = 72
RIGHT_PAD = 72
TEXT_MAX_W = CARD_W - LEFT_PAD - RIGHT_PAD
OUT_DIR = os.path.join("assets", "insta_cards")
USER_AGENT = "CarIssueBot/1.0 (https://carissue.koo1000.com; shineoooh@gmail.com)"

# 브랜드 컬러
BG_DARK = (14, 14, 18)
MARVEL_RED = (226, 54, 54)
COMIC_YELLOW = (255, 212, 0)
WHITE = (255, 255, 255)
BODY_GRAY = (224, 224, 224)  # #E0E0E0


def find_font(weight="extrabold"):
    local_dir = os.path.join("assets", "fonts")
    mapping = {
        "extrabold": ["Pretendard-ExtraBold.ttf", "Pretendard-Bold.ttf"],
        "bold": ["Pretendard-Bold.ttf", "Pretendard-ExtraBold.ttf"],
        "regular": ["Pretendard-Regular.ttf", "Pretendard-Bold.ttf"],
    }
    for fname in mapping.get(weight, mapping["bold"]):
        p = os.path.join(local_dir, fname)
        if os.path.exists(p):
            return p
    for sys_p in (
        "/usr/share/fonts/truetype/nanum/NanumGothicExtraBold.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
        r"C:\Windows\Fonts\malgunbd.ttf",
    ):
        if os.path.exists(sys_p):
            return sys_p
    return None


def load_font(size, weight="extrabold"):
    path = find_font(weight=weight)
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


def draw_tracked_text(draw, pos, text, font, fill, tracking_ratio=-0.02, shadow=True, shadow_offset=3):
    x, y = pos
    tracking = int(font.size * tracking_ratio)
    cx = x
    for ch in text:
        if shadow:
            draw.text((cx + shadow_offset, y + shadow_offset), ch, font=font, fill=(0, 0, 0, 195))
        draw.text((cx, y), ch, font=font, fill=fill)
        bb = draw.textbbox((0, 0), ch, font=font)
        cx += (bb[2] - bb[0]) + tracking


def wrap_korean_eojeol(draw, text, font, max_width, max_lines=2, tracking_ratio=-0.02):
    """한국어 어절(띄어쓰기) 단위로 자연스럽게 줄바꿈"""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []
    words = cleaned.split(" ")
    lines = []
    cur = ""

    for word in words:
        candidate = f"{cur} {word}".strip() if cur else word
        if measure_tracked_width(draw, candidate, font, tracking_ratio) <= max_width:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines:
                    cur = ""
                    break
            # 단일 어절이 max_width를 초과할 때만 글자 단위 분할
            if measure_tracked_width(draw, word, font, tracking_ratio) > max_width:
                part = ""
                for ch in word:
                    if measure_tracked_width(draw, part + ch, font, tracking_ratio) <= max_width:
                        part += ch
                    else:
                        if part:
                            lines.append(part)
                            if len(lines) >= max_lines:
                                part = ""
                                break
                        part = ch
                cur = part
            else:
                cur = word

    if cur and len(lines) < max_lines:
        lines.append(cur)

    joined_len = len(" ".join(lines))
    if len(lines) == max_lines and joined_len < len(cleaned) - 2:
        lines[-1] = lines[-1].rstrip("., ") + "…"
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
    left = int(max(0, nw - target_w) * anchor_x)
    top = int(max(0, nh - target_h) * anchor_y)
    return resized.crop((left, top, left + target_w, top + target_h))


def fit_landscape_preserve(img):
    """가로형 차량 사진이 과도하게 잘리지 않도록 블러 배경 + 원본 비율 최대한 유지"""
    blur_bg = fit_cover(img, CARD_W, CARD_H, zoom=1.12).filter(ImageFilter.GaussianBlur(radius=22))
    blur_bg = ImageEnhance.Brightness(blur_bg).enhance(0.45)
    canvas = blur_bg.convert("RGBA")
    # 상단~중단 영역에 차량 전체 실루엣이 보이도록 가로 꽉 채워 배치
    pw = CARD_W
    ph = int(pw * (img.height / img.width))
    if ph > int(CARD_H * 0.72):
        return fit_cover(img, CARD_W, CARD_H, zoom=1.0, anchor_x=0.5, anchor_y=0.45).convert("RGBA")
    fg = img.resize((pw, ph), Image.Resampling.LANCZOS)
    top_y = max(120, int((CARD_H * 0.62 - ph) / 2) + 80)
    canvas.paste(fg, (0, top_y))
    return canvas


def apply_bottom_gradient(canvas, cover_ratio=0.45, max_alpha=242):
    """하단 cover_ratio 영역까지 부드럽게 올라오는 다크 그라데이션"""
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    start_y = int(CARD_H * (1.0 - cover_ratio))
    span = CARD_H - start_y
    for y in range(start_y, CARD_H):
        t = (y - start_y) / max(1, span)
        alpha = int(min(max_alpha, max_alpha * (t ** 1.25)))
        gdraw.line([(0, y), (CARD_W, y)], fill=(10, 10, 14, alpha))
    return Image.alpha_composite(canvas, grad)


def apply_top_scrim(canvas, end_ratio=0.16, max_alpha=150):
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    end_y = int(CARD_H * end_ratio)
    for y in range(0, end_y):
        t = 1.0 - (y / max(1, end_y))
        gdraw.line([(0, y), (CARD_W, y)], fill=(10, 10, 14, int(max_alpha * (t ** 1.2))))
    return Image.alpha_composite(canvas, grad)


def paste_brand_logo(canvas, x, y, target_h=60):
    logo_path = os.path.join("assets", "logo.png")
    if os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA")
            lw = int(logo.width * (target_h / logo.height))
            logo = logo.resize((lw, target_h), Image.Resampling.LANCZOS)
            canvas.paste(logo, (x, y), logo)
            return lw, target_h
        except Exception:
            pass
    draw = ImageDraw.Draw(canvas)
    draw_tracked_text(draw, (x, y), "CARISSUE", load_font(int(target_h * 0.8), "extrabold"), WHITE)
    return 240, target_h


def draw_category_tag(draw, x, y, text):
    font = load_font(24, "bold")
    tw = measure_tracked_width(draw, text, font)
    bw = tw + 34
    bh = 44
    draw.rounded_rectangle([x, y, x + bw, y + bh], radius=4, fill=MARVEL_RED)
    draw_tracked_text(draw, (x + 17, y + 8), text, font, WHITE, shadow=False)
    return bh


def get_fallback_bg():
    vs_default = os.path.join("assets", "vs", "bmw-g60-vs-benz-w214.jpg")
    if os.path.exists(vs_default):
        return Image.open(vs_default).convert("RGB")
    return Image.new("RGB", (CARD_W, CARD_H), BG_DARK)


def generate_article_cards(post_id, title, subtitle, category, image_sources, summary_points, conclusion):
    """고급 에디토리얼 자동차 매거진 3장 캐러셀 카드뉴스 생성 (1080x1350 JPG)"""
    os.makedirs(OUT_DIR, exist_ok=True)
    out_paths = [
        os.path.join(OUT_DIR, f"{post_id}_1.jpg"),
        os.path.join(OUT_DIR, f"{post_id}_2.jpg"),
        os.path.join(OUT_DIR, f"{post_id}_3.jpg"),
    ]

    if isinstance(image_sources, str):
        image_sources = [image_sources] if image_sources else []

    loaded_imgs = []
    for src in (image_sources or []):
        im = load_image_from_source(src)
        if im:
            loaded_imgs.append(im)
        if len(loaded_imgs) >= 3:
            break
    if not loaded_imgs:
        loaded_imgs = [get_fallback_bg()]

    img1 = loaded_imgs[0]
    img2 = loaded_imgs[1] if len(loaded_imgs) >= 2 else None
    img3 = loaded_imgs[2] if len(loaded_imgs) >= 3 else (loaded_imgs[1] if len(loaded_imgs) >= 2 else None)

    # ---------- 슬라이드 1: 표지 (차량 실루엣 보존 + 하단 45% 그라데이션 + 좌측 정렬 72px) ----------
    if img1.width / max(1, img1.height) > 1.45:
        s1 = fit_landscape_preserve(img1)
    else:
        s1 = fit_cover(img1, CARD_W, CARD_H, zoom=1.0, anchor_x=0.5, anchor_y=0.45).convert("RGBA")
    s1 = apply_top_scrim(s1, end_ratio=0.14, max_alpha=140)
    s1 = apply_bottom_gradient(s1, cover_ratio=0.45, max_alpha=242)
    paste_brand_logo(s1, LEFT_PAD, 48, target_h=58)
    d1 = ImageDraw.Draw(s1)

    f_title = load_font(66, "extrabold")
    f_sub = load_font(32, "regular")
    title_lines = wrap_korean_eojeol(d1, title, f_title, TEXT_MAX_W, max_lines=2)
    sub_lines = wrap_korean_eojeol(d1, subtitle, f_sub, TEXT_MAX_W, max_lines=1)

    # 하단 정렬 계산 (여백 72px 기준)
    total_h = 44 + 22 + len(title_lines) * 86 + (18 + 42 if sub_lines else 0)
    y_cur = CARD_H - 86 - total_h
    draw_category_tag(d1, LEFT_PAD, y_cur, category or "DAILY AUTO NEWS")
    y_cur += 66
    for line in title_lines:
        draw_tracked_text(d1, (LEFT_PAD, y_cur), line, f_title, WHITE, shadow=True, shadow_offset=4)
        y_cur += 86
    if sub_lines:
        y_cur += 14
        draw_tracked_text(d1, (LEFT_PAD, y_cur), sub_lines[0], f_sub, BODY_GRAY, shadow=True, shadow_offset=2)

    s1.convert("RGB").save(out_paths[0], "JPEG", quality=94, optimize=True)

    # ---------- 슬라이드 2: 에디토리얼 서브 스토리 (2번째 사진 풀블리드 + 좌측 정렬 소제목 & #E0E0E0 본문) ----------
    if img2 is not None:
        s2 = fit_cover(img2, CARD_W, CARD_H, zoom=1.0, anchor_x=0.5, anchor_y=0.48).convert("RGBA")
    else:
        # 원문에 사진이 1장뿐인 예외: 가로 원본 비율 유지 + 블러 배경
        s2 = fit_landscape_preserve(img1)
    s2 = apply_bottom_gradient(s2, cover_ratio=0.48, max_alpha=244)
    d2 = ImageDraw.Draw(s2)

    pts = [p.strip() for p in (summary_points or []) if p and p.strip()]
    sub_head = pts[0] if pts else title
    body_copy = " ".join(pts[1:3]) if len(pts) >= 2 else (subtitle or conclusion or "")

    f_s2_head = load_font(54, "extrabold")
    f_s2_body = load_font(32, "regular")
    head_lines = wrap_korean_eojeol(d2, sub_head, f_s2_head, TEXT_MAX_W, max_lines=2)
    body_lines = wrap_korean_eojeol(d2, body_copy, f_s2_body, TEXT_MAX_W, max_lines=3)

    s2_total_h = len(head_lines) * 72 + 24 + len(body_lines) * 48
    y2 = CARD_H - 86 - s2_total_h
    d2.rectangle([LEFT_PAD, y2 - 22, LEFT_PAD + 72, y2 - 14], fill=MARVEL_RED)
    for line in head_lines:
        draw_tracked_text(d2, (LEFT_PAD, y2), line, f_s2_head, WHITE, shadow=True, shadow_offset=3)
        y2 += 72
    y2 += 20
    for line in body_lines:
        draw_tracked_text(d2, (LEFT_PAD, y2), line, f_s2_body, BODY_GRAY, shadow=True, shadow_offset=2)
        y2 += 48

    s2.convert("RGB").save(out_paths[1], "JPEG", quality=94, optimize=True)

    # ---------- 슬라이드 3: 고급 매거진 엔딩 카드 (박스/버튼/도메인 전부 삭제, 2배 로고 + 마무리 헤드라인 + 우측 하단 미니멀 안내) ----------
    if img3 is not None:
        s3 = fit_cover(img3, CARD_W, CARD_H, zoom=1.02, anchor_x=0.5, anchor_y=0.45).convert("RGBA")
    else:
        s3 = fit_cover(img1, CARD_W, CARD_H, zoom=1.22, anchor_x=0.82, anchor_y=0.5).convert("RGBA")
    s3 = apply_bottom_gradient(s3, cover_ratio=0.50, max_alpha=244)
    d3 = ImageDraw.Draw(s3)

    f_end = load_font(52, "extrabold")
    end_lines = wrap_korean_eojeol(d3, conclusion or title, f_end, TEXT_MAX_W, max_lines=2)

    # 하단 좌측: 기존(58px) 대비 2배 크기 고해상도 CARISSUE 로고(116px) + 마무리 헤드라인 2줄
    logo_h = 116
    end_block_h = logo_h + 26 + len(end_lines) * 70
    y3 = CARD_H - 130 - end_block_h
    paste_brand_logo(s3, LEFT_PAD, y3, target_h=logo_h)
    y3 += logo_h + 26
    for line in end_lines:
        draw_tracked_text(d3, (LEFT_PAD, y3), line, f_end, WHITE, shadow=True, shadow_offset=4)
        y3 += 70

    # 우측 하단 미니멀 화이트 타이포 안내 문구
    hint_text = "자세한 비교는 프로필 링크에서 ▸"
    f_hint = load_font(28, "bold")
    htw = measure_tracked_width(d3, hint_text, f_hint)
    draw_tracked_text(d3, (CARD_W - RIGHT_PAD - htw, CARD_H - 78), hint_text, f_hint, WHITE, shadow=True, shadow_offset=2)

    s3.convert("RGB").save(out_paths[2], "JPEG", quality=94, optimize=True)
    return out_paths


def generate_bigmatch_cards(match_data, week_key, total_votes=0):
    """주간 빅매치 3장 에디토리얼 매거진 카드뉴스 (좌측 정렬 72px 그리드 + 10표 미만 방어 로직)"""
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

    # 슬라이드 1: 16:9 원본 무손실 + 하단 좌측 정렬 타이틀
    s1 = fit_landscape_preserve(base_img)
    s1 = apply_bottom_gradient(s1, cover_ratio=0.45, max_alpha=244)
    paste_brand_logo(s1, LEFT_PAD, 48, target_h=58)
    d1 = ImageDraw.Draw(s1)

    headline = f"{match_data['title_a']} VS {match_data['title_b']}"
    sub_copy = "박빙 승부 진행 중! 당신의 선택은?" if is_low_traffic else f"총 {total_votes:,}명 참여 중! 실시간 득표율 확인"
    f_title = load_font(64, "extrabold")
    f_sub = load_font(32, "regular")
    t_lines = wrap_korean_eojeol(d1, headline, f_title, TEXT_MAX_W, max_lines=2)

    y1 = CARD_H - 86 - (44 + 22 + len(t_lines) * 84 + 54)
    draw_category_tag(d1, LEFT_PAD, y1, "VOTING NOW OPEN" if is_low_traffic else "WEEKLY BIG MATCH")
    y1 += 66
    for line in t_lines:
        draw_tracked_text(d1, (LEFT_PAD, y1), line, f_title, WHITE, shadow=True, shadow_offset=4)
        y1 += 84
    draw_tracked_text(d1, (LEFT_PAD, y1 + 12), sub_copy, f_sub, BODY_GRAY, shadow=True, shadow_offset=2)
    s1.convert("RGB").save(out_paths[0], "JPEG", quality=94, optimize=True)

    # 슬라이드 2: 에디토리얼 서브 스토리
    s2 = fit_landscape_preserve(base_img)
    s2 = apply_bottom_gradient(s2, cover_ratio=0.48, max_alpha=244)
    d2 = ImageDraw.Draw(s2)
    f_h2 = load_font(54, "extrabold")
    f_b2 = load_font(32, "regular")
    h2_lines = wrap_korean_eojeol(d2, f"{match_data['short_a']} vs {match_data['short_b']} 핵심 승부처", f_h2, TEXT_MAX_W, max_lines=2)
    b2_lines = wrap_korean_eojeol(d2, f"{match_data['short_a']}({match_data['sub_a']}) vs {match_data['short_b']}({match_data['sub_b']})", f_b2, TEXT_MAX_W, max_lines=3)
    y2 = CARD_H - 86 - (len(h2_lines) * 72 + 24 + len(b2_lines) * 48)
    d2.rectangle([LEFT_PAD, y2 - 22, LEFT_PAD + 72, y2 - 14], fill=MARVEL_RED)
    for line in h2_lines:
        draw_tracked_text(d2, (LEFT_PAD, y2), line, f_h2, WHITE, shadow=True, shadow_offset=3)
        y2 += 72
    y2 += 20
    for line in b2_lines:
        draw_tracked_text(d2, (LEFT_PAD, y2), line, f_b2, BODY_GRAY, shadow=True, shadow_offset=2)
        y2 += 48
    s2.convert("RGB").save(out_paths[1], "JPEG", quality=94, optimize=True)

    # 슬라이드 3: 엔딩 카드 (2배 로고 + 마무리 헤드라인 + 우측 하단 미니멀 안내)
    s3 = fit_cover(base_img, CARD_W, CARD_H, zoom=1.18, anchor_x=0.8, anchor_y=0.5).convert("RGBA")
    s3 = apply_bottom_gradient(s3, cover_ratio=0.50, max_alpha=244)
    d3 = ImageDraw.Draw(s3)
    f_end = load_font(52, "extrabold")
    end_lines = wrap_korean_eojeol(d3, f"당신의 드림카는? {match_data['short_a']} vs {match_data['short_b']}", f_end, TEXT_MAX_W, max_lines=2)
    logo_h = 116
    y3 = CARD_H - 130 - (logo_h + 26 + len(end_lines) * 70)
    paste_brand_logo(s3, LEFT_PAD, y3, target_h=logo_h)
    y3 += logo_h + 26
    for line in end_lines:
        draw_tracked_text(d3, (LEFT_PAD, y3), line, f_end, WHITE, shadow=True, shadow_offset=4)
        y3 += 70

    hint_text = "자세한 비교는 프로필 링크에서 ▸"
    f_hint = load_font(28, "bold")
    htw = measure_tracked_width(d3, hint_text, f_hint)
    draw_tracked_text(d3, (CARD_W - RIGHT_PAD - htw, CARD_H - 78), hint_text, f_hint, WHITE, shadow=True, shadow_offset=2)
    s3.convert("RGB").save(out_paths[2], "JPEG", quality=94, optimize=True)
    return out_paths
