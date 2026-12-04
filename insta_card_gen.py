# insta_card_gen.py - CARISSUE 오리지널 에디토리얼 자동차 매거진 3장 캐러셀 카드뉴스 생성기 (1080x1350)
import io
import math
import os
import re
import urllib.request
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

CARD_W = 1080
CARD_H = 1350
TOP_PHOTO_H = 740          # 상단 55% 영역 (1080 x 740px)
LEFT_PAD = 72
RIGHT_PAD = 72
TEXT_MAX_W = CARD_W - LEFT_PAD - RIGHT_PAD
OUT_DIR = os.path.join("assets", "insta_cards")
LOGO_PATH = os.path.join("assets", "logo.png")
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

# CARISSUE 오리지널 에디토리얼 컬러 팔레트
DEEP_BLACK = (10, 10, 10)          # #0A0A0A
EDITORIAL_RED = (230, 0, 18)       # #E60012
WHITE = (255, 255, 255)            # #FFFFFF
SUB_COPY_WHITE = (220, 220, 225)   # #DCDCE1
BODY_REGULAR = (196, 196, 204)     # #C4C4CC (Bold 첫 문장 순백색과 선명한 대비)
FOOTER_MUTED = (205, 205, 212)     # #CDCDD4
DIVIDER_GRAY = (115, 115, 124)     # #73737C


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


def char_advance(font, ch):
    """공백 포함 정확한 타이포그래피 전진 폭 계산"""
    try:
        return font.getlength(ch)
    except Exception:
        bb = font.getbbox(ch)
        return (bb[2] - bb[0]) if bb else font.size * 0.5


def measure_tracked_width(text, font, tracking_ratio=-0.02):
    if not text:
        return 0.0
    tracking = font.size * tracking_ratio
    total = 0.0
    for i, ch in enumerate(text):
        total += char_advance(font, ch)
        if i < len(text) - 1:
            total += tracking
    return max(0.0, total)


def draw_tracked_text(
    draw,
    pos,
    text,
    font,
    fill,
    tracking_ratio=-0.02,
    shadow=False,
    shadow_offset=3,
    shadow_alpha=185,
):
    x, y = pos
    tracking = font.size * tracking_ratio
    cx = float(x)
    for i, ch in enumerate(text):
        if shadow:
            draw.text(
                (cx + shadow_offset, y + shadow_offset),
                ch,
                font=font,
                fill=(0, 0, 0, shadow_alpha),
            )
        draw.text((cx, y), ch, font=font, fill=fill)
        cx += char_advance(font, ch)
        if i < len(text) - 1:
            cx += tracking
    return cx


def load_brand_logo(target_w):
    """저장소 내 원본 투명 배경 CARISSUE 그래픽 로고 PNG를 LANCZOS 고화질 리사이즈로 로드"""
    for candidate in (LOGO_PATH, os.path.join("assets", "logo-raw.png")):
        if os.path.exists(candidate):
            logo = Image.open(candidate).convert("RGBA")
            w, h = logo.size
            new_w = int(round(target_w))
            new_h = max(1, int(round(h * (new_w / max(1, w)))))
            return logo.resize((new_w, new_h), Image.Resampling.LANCZOS)
    return None


def paste_brand_logo(canvas, x, y, target_w):
    """원본 CARISSUE PNG 로고를 알파 채널 보존 상태로 선명하게 합성"""
    logo = load_brand_logo(target_w)
    if logo is not None:
        canvas.alpha_composite(logo, (int(round(x)), int(round(y))))
        return logo.size
    # 예외 폴백(로고 파일 부재 시에만)
    draw = ImageDraw.Draw(canvas)
    f_fb = load_font(max(20, int(target_w * 0.16)), "extrabold")
    draw_tracked_text(draw, (x, y), "CARISSUE", f_fb, WHITE, tracking_ratio=0.12)
    return int(round(target_w)), int(round(target_w * 0.34))


def draw_editorial_masthead(canvas, center_x, top_y, category_label="NEWS"):
    """슬라이드 1 상단 중앙: 원본 그래픽 로고 PNG(가로 280px) + 자간 넓은 NEWS / BIG MATCH"""
    logo_w = 280
    logo = load_brand_logo(logo_w)
    if logo is not None:
        lw, lh = logo.size
        logo_x = int(round(center_x - lw / 2.0))
        canvas.alpha_composite(logo, (logo_x, int(round(top_y))))
        cat_y = top_y + lh + 10
    else:
        _, lh = paste_brand_logo(canvas, center_x - logo_w / 2.0, top_y, logo_w)
        cat_y = top_y + lh + 10

    draw = ImageDraw.Draw(canvas)
    raw_cat = " ".join((category_label or "NEWS").split()).upper()
    display_cat = raw_cat.replace(" ", "  ") if " " in raw_cat else raw_cat
    f_cat = load_font(19, "bold")
    cat_tracking = 0.56 if raw_cat == "NEWS" else 0.42
    cat_w = measure_tracked_width(display_cat, f_cat, cat_tracking)
    cat_x = center_x - cat_w / 2.0
    draw_tracked_text(
        draw,
        (cat_x, cat_y),
        display_cat,
        f_cat,
        (242, 242, 246),
        tracking_ratio=cat_tracking,
        shadow=True,
        shadow_offset=2,
        shadow_alpha=155,
    )


def draw_small_right_triangle(canvas, x, center_y, size=10, fill=WHITE):
    """Pretendard 폰트에 없는 '▸' 글리프를 안티앨리어싱 벡터 삼각형으로 선명하게 렌더링"""
    scale = 4
    pad = 2
    w_px = int((size + pad * 2) * scale)
    h_px = int((size + pad * 2) * scale)
    tri_img = Image.new("RGBA", (w_px, h_px), (0, 0, 0, 0))
    td = ImageDraw.Draw(tri_img)
    p1 = (pad * scale, pad * scale)
    p2 = ((pad + size * 0.82) * scale, (pad + size * 0.5) * scale)
    p3 = (pad * scale, (pad + size) * scale)
    td.polygon([p1, p2, p3], fill=(*fill[:3], 255))
    tri_small = tri_img.resize((w_px // scale, h_px // scale), Image.Resampling.LANCZOS)
    top_y = int(round(center_y - (size + pad * 2) / 2.0))
    canvas.alpha_composite(tri_small, (int(round(x - pad)), top_y))


def wrap_korean_eojeol(text, font, max_width, max_lines=2, tracking_ratio=-0.025):
    """한국어 어절·의미 단위로 균형 잡힌 자연스러운 줄바꿈"""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return []

    # 한 줄에 들어가면 그대로 반환
    if measure_tracked_width(cleaned, font, tracking_ratio) <= max_width:
        return [cleaned]

    words = cleaned.split(" ")

    # 2줄 헤드라인은 쉼표/구두점/따옴표 의미 단위와 좌우 균형을 함께 고려해 최적 분할점 탐색
    if max_lines == 2 and len(words) >= 2:
        best_pair = None
        best_score = float("inf")
        open_quotes = ("‘", "“", "'", '"', "(", "[")
        close_punct = (",", "·", ":", "—", "-", "?", "!", "’", "”", "'", '"', ")")

        for split_idx in range(1, len(words)):
            l1 = " ".join(words[:split_idx])
            l2 = " ".join(words[split_idx:])
            w1 = measure_tracked_width(l1, font, tracking_ratio)
            w2 = measure_tracked_width(l2, font, tracking_ratio)
            if w1 <= max_width and w2 <= max_width:
                balance = abs(w1 - w2) / max(1.0, max_width)
                score = balance * 1.10
                prev_w = words[split_idx - 1]
                next_w = words[split_idx]
                # 쉼표·구두점 직후 분절에 높은 가산점(한국어 절·의미 단위 우선 보존)
                if prev_w.endswith((",", "·", ":", "—", "?", "!")):
                    if w1 >= max_width * 0.28 and w2 >= max_width * 0.28:
                        score -= 0.72
                    else:
                        score -= 0.35
                elif prev_w.endswith(close_punct):
                    score -= 0.35
                # 여는 따옴표 바로 뒤나 닫히지 않은 따옴표 내부 분절 페널티
                if prev_w.startswith(open_quotes) and not prev_w.endswith(("’", "”", "'", '"', ")")):
                    score += 0.35
                # 2번째 줄이 너무 짧은 고아 어절(1어절 & 전체 폭의 24% 미만) 페널티
                if len(words) - split_idx == 1 and w2 < max_width * 0.24:
                    score += 0.32
                # 1번째 줄이 2번째 줄보다 지나치게 짧은 역삼각형 완화 (쉼표 절 분절 제외)
                if not prev_w.endswith((",", "·", ":", "—")) and w1 < w2 * 0.62:
                    score += 0.16
                # 'VS' 앞뒤 자연스러운 분절 보너스
                if next_w.upper() == "VS" or prev_w.upper() == "VS":
                    score -= 0.24
                if score < best_score:
                    best_score = score
                    best_pair = [l1, l2]

        if best_pair:
            return best_pair

    # 일반 다중 줄 어절 단위 줄바꿈
    lines = []
    cur = ""
    for word in words:
        candidate = f"{cur} {word}".strip() if cur else word
        if measure_tracked_width(candidate, font, tracking_ratio) <= max_width:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
                if len(lines) >= max_lines:
                    cur = ""
                    break
            if measure_tracked_width(word, font, tracking_ratio) > max_width:
                part = ""
                for ch in word:
                    if measure_tracked_width(part + ch, font, tracking_ratio) <= max_width:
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

    # 말줄임 처리가 꼭 필요할 때만 깔끔하게 적용
    joined = " ".join(lines)
    if len(lines) == max_lines and len(joined) < len(cleaned) - 2:
        last = lines[-1].rstrip(".,· ")
        while last and measure_tracked_width(last + "…", font, tracking_ratio) > max_width:
            last = last[:-1].rstrip(".,· ")
        lines[-1] = (last + "…") if last else "…"

    return lines


def fit_headline_lines(text, max_width, start_size=62, min_size=48, max_lines=2, weight="extrabold", tracking_ratio=-0.025):
    """헤드라인이 잘리지 않고 지정 줄 수 안에 자연스럽게 들어가도록 폰트 크기 자동 미세 조정"""
    cleaned = " ".join((text or "").split())
    for sz in range(start_size, min_size - 1, -2):
        font = load_font(sz, weight)
        lines = wrap_korean_eojeol(cleaned, font, max_width, max_lines=max_lines, tracking_ratio=tracking_ratio)
        if lines and not lines[-1].endswith("…"):
            return font, lines
    font = load_font(min_size, weight)
    return font, wrap_korean_eojeol(cleaned, font, max_width, max_lines=max_lines, tracking_ratio=tracking_ratio)


def fit_single_line_text(text, max_width, start_size=44, min_size=26, weight="extrabold", tracking_ratio=-0.02):
    """소제목·서브카피가 1줄 안에 깔끔하게 들어오도록 폰트 크기 자동 최적화"""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return load_font(start_size, weight), ""
    for sz in range(start_size, min_size - 1, -2):
        font = load_font(sz, weight)
        if measure_tracked_width(cleaned, font, tracking_ratio) <= max_width:
            return font, cleaned
    font = load_font(min_size, weight)
    lines = wrap_korean_eojeol(cleaned, font, max_width, max_lines=1, tracking_ratio=tracking_ratio)
    return font, (lines[0] if lines else cleaned)


def split_first_sentence(text):
    """소수점(1.8, 30.6kg·m 등)을 깨지 않고 첫 번째 문장과 나머지 문장으로 정확히 분리"""
    cleaned = " ".join((text or "").split())
    if not cleaned:
        return "", ""

    # 마침표/물음표/느낌표 뒤 공백 기준 (앞이 숫자가 아니고 소수점 패턴 제외)
    for m in re.finditer(r"([.!?])(?=\s|$)", cleaned):
        pos = m.start()
        ch = m.group(1)
        if ch == "." and pos > 0 and pos + 1 < len(cleaned):
            if cleaned[pos - 1].isdigit() and cleaned[pos + 1].isdigit():
                continue
        # 약어/소수점 보호: 바로 뒤가 공백이면서 문장 길이가 충분히 확보된 첫 종결부호
        end_idx = m.end()
        if end_idx >= 12:
            first = cleaned[:end_idx].strip()
            rest = cleaned[end_idx:].strip()
            if rest:
                return first, rest
            return first, ""

    # 종결부호가 없는 단문 조합일 경우 쉼표/중점 기준으로 대비 부여
    if ", " in cleaned:
        idx = cleaned.find(", ")
        if idx >= 10:
            return cleaned[: idx + 1].strip(), cleaned[idx + 2 :].strip()

    return cleaned, ""


def wrap_mixed_editorial_body(first_sentence, rest_sentences, bold_font, reg_font, max_width, max_lines=3, tracking_ratio=-0.015):
    """첫 문장(Bold) + 나머지 문장(Regular)을 어절 단위로 인라인 혼합 줄바꿈"""
    tokens = []
    for w in (first_sentence or "").split():
        tokens.append((w, True))
    for w in (rest_sentences or "").split():
        tokens.append((w, False))

    if not tokens:
        return [], False

    lines = []
    cur_line = []
    cur_w = 0.0
    truncated = False

    def token_width(word, is_bold):
        f = bold_font if is_bold else reg_font
        return measure_tracked_width(word, f, tracking_ratio)

    space_w_bold = char_advance(bold_font, " ") + bold_font.size * tracking_ratio
    space_w_reg = char_advance(reg_font, " ") + reg_font.size * tracking_ratio

    for idx, (word, is_bold) in enumerate(tokens):
        ww = token_width(word, is_bold)
        sp_w = (space_w_bold if is_bold else space_w_reg) if cur_line else 0.0

        if cur_w + sp_w + ww <= max_width or not cur_line:
            cur_line.append((word, is_bold))
            cur_w += sp_w + ww
        else:
            lines.append(cur_line)
            if len(lines) >= max_lines:
                truncated = True
                cur_line = []
                break
            cur_line = [(word, is_bold)]
            cur_w = ww

    if cur_line and len(lines) < max_lines:
        lines.append(cur_line)

    if truncated and lines:
        last_line = lines[-1]
        if last_line:
            w_last, b_last = last_line[-1]
            w_last = w_last.rstrip(".,· ") + "…"
            last_line[-1] = (w_last, b_last)

    return lines, truncated


def fit_mixed_editorial_body(body_text, max_width, start_size=31, min_size=26, max_lines=3, tracking_ratio=-0.015):
    """첫 문장 Bold + 나머지 Regular 본문이 2~3줄(최대 max_lines) 안에 잘리지 않고 들어가도록 최적화"""
    first_sent, rest_sent = split_first_sentence(body_text)
    for sz in range(start_size, min_size - 1, -1):
        f_bold = load_font(sz, "bold")
        f_reg = load_font(sz, "regular")
        lines, truncated = wrap_mixed_editorial_body(
            first_sent, rest_sent, f_bold, f_reg, max_width, max_lines=max_lines, tracking_ratio=tracking_ratio
        )
        if not truncated:
            return f_bold, f_reg, lines

    # 그래도 길면 max_lines+1(최대 4줄)까지 허용하되 폰트 27px로 깔끔하게 수용
    f_bold = load_font(min_size, "bold")
    f_reg = load_font(min_size, "regular")
    lines, _ = wrap_mixed_editorial_body(
        first_sent, rest_sent, f_bold, f_reg, max_width, max_lines=max_lines + 1, tracking_ratio=tracking_ratio
    )
    return f_bold, f_reg, lines


def draw_mixed_editorial_lines(draw, x, y, lines, f_bold, f_reg, line_height, tracking_ratio=-0.015):
    cy = y
    for line_tokens in lines:
        cx = float(x)
        for t_idx, (word, is_bold) in enumerate(line_tokens):
            font = f_bold if is_bold else f_reg
            color = WHITE if is_bold else BODY_REGULAR
            if t_idx > 0:
                cx += char_advance(font, " ") + font.size * tracking_ratio
            cx = draw_tracked_text(
                draw,
                (cx, cy),
                word,
                font,
                color,
                tracking_ratio=tracking_ratio,
                shadow=False,
            )
            cx += font.size * tracking_ratio
        cy += line_height
    return cy


def load_image_from_source(src, min_w=380, min_h=180):
    if not src:
        return None
    try:
        im = None
        if os.path.exists(src):
            im = Image.open(src).convert("RGB")
        elif src.startswith("/"):
            local_p = src.lstrip("/")
            if os.path.exists(local_p):
                im = Image.open(local_p).convert("RGB")
        elif src.startswith("http"):
            req = urllib.request.Request(src, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=15) as resp:
                im = Image.open(io.BytesIO(resp.read())).convert("RGB")
        if im is None:
            return None
        w, h = im.size
        ratio = w / max(1, h)
        if w < min_w or h < min_h or ratio > 3.6 or ratio < 0.42:
            print(f"[CardGen] 저해상도/배너 이미지 제외 ({w}x{h}): {src}")
            return None
        return im
    except Exception as e:
        print(f"[CardGen] 배경 이미지 로드 실패 ({src}): {e}")
    return None


def fit_cover(img, target_w, target_h, zoom=1.0, anchor_x=0.5, anchor_y=0.5):
    w, h = img.size
    scale = max(target_w / w, target_h / h) * zoom
    nw, nh = max(target_w, int(round(w * scale))), max(target_h, int(round(h * scale)))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = int(round(max(0, nw - target_w) * anchor_x))
    top = int(round(max(0, nh - target_h) * anchor_y))
    return resized.crop((left, top, left + target_w, top + target_h))


def create_cover_canvas(img):
    """슬라이드 1용: 차량 전체 실루엣이 최대한 잘리지 않도록 프레이밍"""
    ar = img.width / max(1, img.height)

    # 세로/정방형에 가까운 이미지는 자연스럽게 풀블리드
    if ar <= 1.15:
        return fit_cover(img, CARD_W, CARD_H, zoom=1.0, anchor_x=0.5, anchor_y=0.45).convert("RGBA")

    # 가로형 차량 사진: 어두운 블러 배경 + 원본 가로 비율 100% 보존 차량 히어로 + 상/하단 소프트 페더링
    blur_bg = fit_cover(img, CARD_W, CARD_H, zoom=1.18, anchor_x=0.5, anchor_y=0.48)
    blur_bg = blur_bg.filter(ImageFilter.GaussianBlur(radius=34))
    blur_bg = ImageEnhance.Brightness(blur_bg).enhance(0.32)
    canvas = blur_bg.convert("RGBA")

    pw = CARD_W
    ph = int(round(pw * (img.height / img.width)))
    fg = img.resize((pw, ph), Image.Resampling.LANCZOS).convert("RGBA")

    # 상단 마스트헤드(로고 280px + NEWS) 아래 ~ 하단 타이틀 위 시각 중심에 차량 실루엣 배치
    hero_center_y = 580
    top_y = int(round(hero_center_y - ph / 2.0))
    top_y = max(185, min(top_y, 295))

    # 경계선이 딱딱해 보이지 않도록 상단/하단 가장자리만 부드럽게 알파 페더링
    mask = Image.new("L", (pw, ph), 255)
    mdraw = ImageDraw.Draw(mask)
    top_feather = min(90, ph // 6)
    bot_feather = min(130, ph // 4)
    for y in range(top_feather):
        t = y / max(1, top_feather)
        a = int(255 * (0.5 - 0.5 * math.cos(math.pi * t)))
        mdraw.line([(0, y), (pw, y)], fill=a)
    for i in range(bot_feather):
        y = ph - 1 - i
        t = i / max(1, bot_feather)
        a = int(255 * (0.5 - 0.5 * math.cos(math.pi * t)))
        mdraw.line([(0, y), (pw, y)], fill=a)

    fg.putalpha(mask)
    canvas.alpha_composite(fg, (0, top_y))
    return canvas


def apply_top_gradient(canvas, cover_ratio=0.22, max_alpha=200):
    """상단 22% 영역 은은한 다크 그라데이션"""
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    end_y = int(round(CARD_H * cover_ratio))
    for y in range(0, end_y):
        t = 1.0 - (y / max(1, end_y))
        alpha = int(round(max_alpha * (t ** 1.35)))
        gdraw.line([(0, y), (CARD_W, y)], fill=(*DEEP_BLACK, alpha))
    return Image.alpha_composite(canvas, grad)


def apply_bottom_gradient(canvas, cover_ratio=0.45, max_alpha=255):
    """하단 45% 영역까지 부드럽게 올라오는 딥블랙 그라데이션"""
    grad = Image.new("RGBA", (CARD_W, CARD_H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    start_y = int(round(CARD_H * (1.0 - cover_ratio)))
    span = CARD_H - start_y
    for y in range(start_y, CARD_H):
        t = (y - start_y) / max(1, span)
        # 부드럽게 시작해 하단 텍스트 구간(하위 60%)에서는 완전히 선명한 딥블랙 도달
        eased = min(1.0, (t / 0.72) ** 1.45)
        alpha = int(round(max_alpha * eased))
        gdraw.line([(0, y), (CARD_W, y)], fill=(*DEEP_BLACK, alpha))
    return Image.alpha_composite(canvas, grad)


def create_editorial_top_photo_canvas(img, detail_crop=False):
    """
    슬라이드 2/3 공통: 상단 55%(1080x740px) 원본 비율 유지 사진 + 하단 45% 딥블랙(#0A0A0A) 그리드.
    - detail_crop=False: 가로형 사진의 양옆을 절대 자르지 않고 원본 비율 그대로 배치.
    - detail_crop=True: 원문 사진이 1장뿐일 때 슬라이드 3용 차량 디테일 크롭 프레임.
    """
    canvas = Image.new("RGBA", (CARD_W, CARD_H), (*DEEP_BLACK, 255))

    if detail_crop:
        # 차량 전면/측면 디테일(헤드램프·그릴·휠 라인)에 포커스된 1080x740 크롭
        fg = fit_cover(img, CARD_W, TOP_PHOTO_H, zoom=1.42, anchor_x=0.72, anchor_y=0.52).convert("RGBA")
        photo_top = 0
        photo_h = TOP_PHOTO_H
    else:
        pw = CARD_W
        ph = int(round(pw * (img.height / max(1, img.width))))
        if ph <= TOP_PHOTO_H:
            # 가로형 원본 비율 100% 무손실 배치 (양옆 절대 크롭 없음)
            fg = img.resize((pw, ph), Image.Resampling.LANCZOS).convert("RGBA")
            # 16:9(608px)나 3:2(720px) 모두 상단에 깔끔하게 밀착 배치 (불필요한 상단 검은 띠 방지)
            photo_top = 0
            photo_h = ph
        else:
            ar = img.width / max(1, img.height)
            if ar >= 1.15:
                # 4:3 등 약간 높은 가로 사진: 양옆 100% 보존하고 상하만 미세 트리밍해 740px 맞춤
                resized = img.resize((pw, ph), Image.Resampling.LANCZOS)
                crop_top = int(round((ph - TOP_PHOTO_H) * 0.48))
                fg = resized.crop((0, crop_top, pw, crop_top + TOP_PHOTO_H)).convert("RGBA")
            else:
                # 세로형 사진: 양옆이 잘리지 않도록 높이 740px 기준 맞추고 어두운 블러 사이드필
                side_bg = fit_cover(img, CARD_W, TOP_PHOTO_H, zoom=1.15).filter(ImageFilter.GaussianBlur(radius=28))
                side_bg = ImageEnhance.Brightness(side_bg).enhance(0.30).convert("RGBA")
                nh = TOP_PHOTO_H
                nw = int(round(nh * ar))
                fg_in = img.resize((nw, nh), Image.Resampling.LANCZOS).convert("RGBA")
                side_bg.alpha_composite(fg_in, ((CARD_W - nw) // 2, 0))
                fg = side_bg
            photo_top = 0
            photo_h = TOP_PHOTO_H

    # 사진 하단 경계선을 딥블랙(#0A0A0A)과 자연스럽게 잇는 부드러운 블랙 그라데이션 블렌딩
    blend_h = min(195, max(120, int(photo_h * 0.28)))
    grad = Image.new("RGBA", (CARD_W, photo_h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(grad)
    start_y = photo_h - blend_h
    for y in range(start_y, photo_h):
        t = (y - start_y) / max(1, blend_h - 1)
        alpha = int(round(255 * (t ** 1.55)))
        gdraw.line([(0, y), (CARD_W, y)], fill=(*DEEP_BLACK, alpha))

    blended_photo = Image.alpha_composite(fg, grad)
    canvas.alpha_composite(blended_photo, (0, photo_top))
    return canvas, photo_top + photo_h


def draw_slide2_footer(canvas):
    """슬라이드 2 최하단 중앙: 원본 그래픽 로고 PNG (미니멀 크기 가로 140px)"""
    logo = load_brand_logo(140)
    if logo is not None:
        lw, lh = logo.size
        x = (CARD_W - lw) / 2.0
        y = CARD_H - 52 - lh
        canvas.alpha_composite(logo, (int(round(x)), int(round(y))))
    else:
        paste_brand_logo(canvas, (CARD_W - 140) / 2.0, CARD_H - 100, 140)


def draw_slide3_footer(canvas):
    """슬라이드 3 최하단: 좌측 대형 원본 그래픽 로고 PNG(가로 320px) + 우측 하단 프로필 링크 안내 ▸"""
    logo_w = 320
    logo = load_brand_logo(logo_w)
    if logo is not None:
        lw, lh = logo.size
        logo_y = CARD_H - 52 - lh
        canvas.alpha_composite(logo, (LEFT_PAD, int(round(logo_y))))
    else:
        lw, lh = paste_brand_logo(canvas, LEFT_PAD, CARD_H - 160, logo_w)
        logo_y = CARD_H - 52 - lh

    draw = ImageDraw.Draw(canvas)
    f_cta = load_font(24, "bold")
    cta_txt = "자세한 제원·비교는 프로필 링크에서"
    cta_tr = -0.02
    tri_gap = 12.0
    tri_size = 12.0

    w_cta = measure_tracked_width(cta_txt, f_cta, cta_tr)
    total_cta_w = w_cta + tri_gap + tri_size
    cta_x = CARD_W - RIGHT_PAD - total_cta_w

    # 우측 하단 안내 문구를 좌측 로고의 시각 중심 하단 라인에 깔끔하게 정렬
    bb_cta = f_cta.getbbox("가")
    cta_h = bb_cta[3] - bb_cta[1]
    cta_y = logo_y + lh - cta_h - 14

    draw_tracked_text(draw, (cta_x, cta_y), cta_txt, f_cta, WHITE, tracking_ratio=cta_tr, shadow=False)
    cta_mid_y = cta_y + (bb_cta[1] + bb_cta[3]) / 2.0
    draw_small_right_triangle(canvas, cta_x + w_cta + tri_gap, cta_mid_y, size=tri_size, fill=WHITE)


def render_editorial_lower_section(canvas, photo_bottom, subhead_text, body_text, footer_reserve=130):
    """슬라이드 2/3 공통 하단 45% 딥블랙 에디토리얼 본문 영역 렌더링"""
    draw = ImageDraw.Draw(canvas)

    # 1줄 굵은 흰색 소제목
    f_sub, sub_line = fit_single_line_text(
        subhead_text, TEXT_MAX_W, start_size=44, min_size=32, weight="extrabold", tracking_ratio=-0.025
    )
    # 2~3줄 혼합 굵기(첫 문장 Bold, 나머지 Regular) 스토리 본문
    f_body_b, f_body_r, body_lines = fit_mixed_editorial_body(
        body_text, TEXT_MAX_W, start_size=31, min_size=26, max_lines=3, tracking_ratio=-0.015
    )

    body_lh = int(round(f_body_b.size * 1.68))
    rule_h = 4
    rule_gap = 24
    sub_h = int(round(f_sub.size * 1.25))
    sub_to_body_gap = 28
    block_h = rule_h + rule_gap + sub_h + sub_to_body_gap + len(body_lines) * body_lh

    # 사진 하단과 푸터 영역 사이 황금비 위치에 배치
    zone_top = max(photo_bottom + 24, 710)
    zone_bottom = CARD_H - footer_reserve
    avail_h = max(block_h, zone_bottom - zone_top)
    y_start = int(round(zone_top + (avail_h - block_h) * 0.36))
    y_start = max(photo_bottom + 20, min(y_start, zone_bottom - block_h))

    # 얇은 에디토리얼 레드 액센트 바
    draw.rectangle([LEFT_PAD, y_start, LEFT_PAD + 52, y_start + rule_h], fill=EDITORIAL_RED)
    y_cur = y_start + rule_h + rule_gap

    # 굵은 흰색 소제목 (1줄)
    draw_tracked_text(draw, (LEFT_PAD, y_cur), sub_line, f_sub, WHITE, tracking_ratio=-0.025, shadow=False)
    y_cur += sub_h + sub_to_body_gap

    # 첫 문장 Bold + 나머지 문장 Regular 본문
    draw_mixed_editorial_lines(draw, LEFT_PAD, y_cur, body_lines, f_body_b, f_body_r, body_lh, tracking_ratio=-0.015)


def get_fallback_bg():
    vs_default = os.path.join("assets", "vs", "bmw-g60-vs-benz-w214.jpg")
    if os.path.exists(vs_default):
        return Image.open(vs_default).convert("RGB")
    return Image.new("RGB", (CARD_W, CARD_H), DEEP_BLACK)


def save_card_jpeg(canvas, out_path):
    """기존 구버전 파일이 남아 있더라도 무조건 최신 에디토리얼 레이아웃으로 강제 덮어쓰기"""
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    if os.path.exists(out_path):
        try:
            os.remove(out_path)
        except OSError:
            pass
    canvas.convert("RGB").save(out_path, "JPEG", quality=95, subsampling=0, optimize=True)


def render_cover_slide(img, headline, sub_copy, top_category="NEWS"):
    """슬라이드 1: CARISSUE 오리지널 매거진 커버 표지"""
    s1 = create_cover_canvas(img)
    s1 = apply_top_gradient(s1, cover_ratio=0.22, max_alpha=205)
    s1 = apply_bottom_gradient(s1, cover_ratio=0.45, max_alpha=255)
    draw_editorial_masthead(s1, CARD_W / 2.0, 36, category_label=top_category)

    d1 = ImageDraw.Draw(s1)
    f_title, title_lines = fit_headline_lines(
        headline, TEXT_MAX_W, start_size=60, min_size=46, max_lines=2, weight="extrabold", tracking_ratio=-0.025
    )
    f_sub, sub_line = fit_single_line_text(
        sub_copy, TEXT_MAX_W, start_size=29, min_size=23, weight="regular", tracking_ratio=-0.015
    )

    title_lh = int(round(f_title.size * 1.32))
    rule_gap_top = 24
    rule_h = 4
    rule_gap_bot = 24
    sub_h = int(round(f_sub.size * 1.25)) if sub_line else 0

    total_h = len(title_lines) * title_lh + rule_gap_top + rule_h + (rule_gap_bot + sub_h if sub_line else 0)
    y_cur = CARD_H - 86 - total_h

    for line in title_lines:
        draw_tracked_text(
            d1,
            (LEFT_PAD, y_cur),
            line,
            f_title,
            WHITE,
            tracking_ratio=-0.025,
            shadow=True,
            shadow_offset=3,
            shadow_alpha=180,
        )
        y_cur += title_lh

    # 얇은 레드(#E60012) 가로 구분선
    y_rule = y_cur + rule_gap_top - int(round(f_title.size * 0.16))
    d1.rectangle([LEFT_PAD, y_rule, LEFT_PAD + 96, y_rule + rule_h], fill=EDITORIAL_RED)

    # 한 줄 핵심 서브 카피
    if sub_line:
        y_sub = y_rule + rule_h + rule_gap_bot
        draw_tracked_text(
            d1,
            (LEFT_PAD, y_sub),
            sub_line,
            f_sub,
            SUB_COPY_WHITE,
            tracking_ratio=-0.015,
            shadow=False,
        )

    return s1


def generate_article_cards(
    post_id,
    title,
    subtitle,
    category,
    image_sources,
    summary_points,
    conclusion,
    slide2_title=None,
    slide2_body=None,
    slide3_title=None,
    slide3_body=None,
):
    """CARISSUE 오리지널 에디토리얼 자동차 매거진 3장 캐러셀 카드뉴스 생성 (1080x1350 JPG)"""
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

    # 이미지 수에 따른 슬라이드 분기:
    # - 3장: 슬라이드 1, 2, 3에 순서대로 서로 다른 사진 3장 배치
    # - 2장: 슬라이드 1(사진1), 슬라이드 2(사진2 원본 비율), 슬라이드 3(사진1 디테일 크롭)
    # - 1장 예외: 슬라이드 1(커버), 슬라이드 2(원본 비율 가로 프레임), 슬라이드 3(차량 디테일 크롭 프레임)
    img_count = len(loaded_imgs)
    img1 = loaded_imgs[0]
    if img_count >= 3:
        img2, s2_detail = loaded_imgs[1], False
        img3, s3_detail = loaded_imgs[2], False
    elif img_count == 2:
        img2, s2_detail = loaded_imgs[1], False
        img3, s3_detail = loaded_imgs[0], True
    else:
        img2, s2_detail = loaded_imgs[0], False
        img3, s3_detail = loaded_imgs[0], True

    # 텍스트 폴백 구성
    pts = [p.strip() for p in (summary_points or []) if p and p.strip()]
    s2_head = (slide2_title or (pts[0] if pts else title)).strip()
    if slide2_body and slide2_body.strip():
        s2_copy = slide2_body.strip()
    elif len(pts) >= 3:
        s2_copy = f"{pts[0].rstrip('.')}. {pts[1].rstrip('.')}."
    elif len(pts) == 2:
        s2_copy = f"{pts[0].rstrip('.')}. {pts[1].rstrip('.')}."
    else:
        s2_copy = subtitle or conclusion or title

    s3_head = (slide3_title or (conclusion if conclusion and len(conclusion) <= 28 else (pts[-1] if pts else "핵심 요약"))).strip()
    if slide3_body and slide3_body.strip():
        s3_copy = slide3_body.strip()
    else:
        c_main = (conclusion or title).rstrip(".")
        c_rest = (pts[2] if len(pts) >= 3 else (subtitle or "")).rstrip(".")
        s3_copy = f"{c_main}. {c_rest}." if (c_rest and c_rest != c_main) else f"{c_main}."

    # 슬라이드 1: 매거진 커버 표지
    s1 = render_cover_slide(img1, title, subtitle, top_category="NEWS")
    save_card_jpeg(s1, out_paths[0])

    # 슬라이드 2: 상단 55% 원본 비율 사진 + 하단 45% 에디토리얼 본문 1
    s2, p2_bot = create_editorial_top_photo_canvas(img2, detail_crop=s2_detail)
    render_editorial_lower_section(s2, p2_bot, s2_head, s2_copy)
    draw_slide2_footer(s2)
    save_card_jpeg(s2, out_paths[1])

    # 슬라이드 3: 상단 55% 원본 비율 사진(또는 디테일 크롭) + 하단 45% 에디토리얼 본문 2 & CTA
    s3, p3_bot = create_editorial_top_photo_canvas(img3, detail_crop=s3_detail)
    render_editorial_lower_section(s3, p3_bot, s3_head, s3_copy, footer_reserve=195)
    draw_slide3_footer(s3)
    save_card_jpeg(s3, out_paths[2])

    return out_paths


def _find_bigmatch_car_images(match_id):
    """matches.json의 빅매치 ID에 대응하는 개별 차량 사진(A, B) 탐색"""
    mapping = {
        "bmw-g60-vs-benz-w214": ("bmw_g60.jpg", "benz_w214.jpg"),
        "sorento-mq4-vs-santafe-mx5": ("sorento_mq4.jpg", "santafe_mx5.jpg"),
        "grandeur-gn7-vs-k8-gl3": ("grandeur_gn7.jpg", "kia_k8.jpg"),
        "gv70-vs-glc-x254": ("genesis_gv70.jpg", "benz_glc.jpg"),
        "ioniq5-vs-modely": ("ioniq5.jpg", "model_y.jpg"),
    }
    pair = mapping.get(match_id)
    if not pair:
        return None, None
    p_a = os.path.join("assets", "vs", pair[0])
    p_b = os.path.join("assets", "vs", pair[1])
    im_a = load_image_from_source(p_a) if os.path.exists(p_a) else None
    im_b = load_image_from_source(p_b) if os.path.exists(p_b) else None
    return im_a, im_b


def generate_bigmatch_cards(match_data, week_key, total_votes=0):
    """주간 빅매치 3장 CARISSUE 오리지널 에디토리얼 카드뉴스 (1080x1350 JPG)"""
    os.makedirs(OUT_DIR, exist_ok=True)
    slug = f"bigmatch_{match_data['id']}_{week_key}"
    out_paths = [
        os.path.join(OUT_DIR, f"{slug}_1.jpg"),
        os.path.join(OUT_DIR, f"{slug}_2.jpg"),
        os.path.join(OUT_DIR, f"{slug}_3.jpg"),
    ]

    poster_path = os.path.join("assets", "vs", f"{match_data['id']}.jpg")
    base_img = load_image_from_source(poster_path) or get_fallback_bg()
    car_a_img, car_b_img = _find_bigmatch_car_images(match_data["id"])
    is_low_traffic = total_votes < 10

    # 슬라이드 1: 매거진 커버 표지 (상단 BIG MATCH)
    headline = f"{match_data['title_a']} VS {match_data['title_b']}"
    sub_copy = (
        "박빙의 라이벌 승부 진행 중, 당신의 선택은?"
        if is_low_traffic
        else f"총 {total_votes:,}명 참여 중! 실시간 라이벌 득표율 확인"
    )
    s1 = render_cover_slide(base_img, headline, sub_copy, top_category="BIG MATCH")
    save_card_jpeg(s1, out_paths[0])

    # 슬라이드 2: 상단 55% 원본 비율 사진 + 하단 45% 에디토리얼 본문 1
    img2 = car_a_img or base_img
    s2, p2_bot = create_editorial_top_photo_canvas(img2, detail_crop=False)
    s2_head = f"{match_data['short_a']} vs {match_data['short_b']} 핵심 매력"
    s2_body = (
        f"{match_data['short_a']}는 {match_data['sub_a']}으로 강한 존재감을 드러냅니다. "
        f"반면 {match_data['short_b']}는 {match_data['sub_b']}을 앞세워 맞섭니다."
    )
    render_editorial_lower_section(s2, p2_bot, s2_head, s2_body)
    draw_slide2_footer(s2)
    save_card_jpeg(s2, out_paths[1])

    # 슬라이드 3: 상단 55% 원본 비율 사진(또는 디테일 크롭) + 하단 45% 에디토리얼 결론 & CTA
    img3 = car_b_img or base_img
    s3, p3_bot = create_editorial_top_photo_canvas(img3, detail_crop=(car_b_img is None))
    s3_head = "최종 승자는 독자 여러분의 선택"
    s3_body = (
        f"두 모델은 주행 감각과 공간 활용, 유지비에서 뚜렷한 차이를 보입니다. "
        f"제원표와 실구매가 상세 비교를 확인하고 지금 라이벌 투표에 참여해 보세요."
    )
    render_editorial_lower_section(s3, p3_bot, s3_head, s3_body, footer_reserve=195)
    draw_slide3_footer(s3)
    save_card_jpeg(s3, out_paths[2])

    return out_paths
