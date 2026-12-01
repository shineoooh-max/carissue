# generate_comic_vs.py - 마블 코믹스 스타일 VS 대결 일러스트 자동 생성 모듈
import os
import json
import time
import urllib.parse
import urllib.request

MATCHES_PATH = "matches.json"
VS_DIR = os.path.join("assets", "vs")
USER_AGENT = "CarIssueBot/1.0 (https://carissue.koo1000.com; shineoooh@gmail.com)"


def build_prompt(car_a_en, car_b_en):
    return (
        "2D American Marvel comic book ink illustration, bright vivid colors, single split-screen panel (NOT 4-panel grid), "
        "NO dark studio background, NO realistic photography, no text, no letters, no watermark. "
        f"Left car: {car_a_en} vs Right car: {car_b_en} racing head-to-head on a bright daytime asphalt road, "
        "diagonal ink black split line in the center, bold black ink outlines, Ben-Day halftone dots, "
        "red and yellow speed lines, central explosive comic spark. "
        "2D American Marvel comic book ink illustration, bright vivid colors, single split-screen panel, NO realistic photography."
    )


def try_generate_with_genai(prompt, out_path):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return False
    try:
        from google import genai
        client = genai.Client(api_key=api_key, http_options={"timeout": 60000})

        # 1순위: gemini-3.1-flash-image-preview
        try:
            resp = client.models.generate_content(
                model="gemini-3.1-flash-image-preview",
                contents=prompt,
            )
            for cand in getattr(resp, "candidates", []) or []:
                for part in getattr(cand.content, "parts", []) or []:
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        with open(out_path, "wb") as f:
                            f.write(inline.data)
                        if os.path.getsize(out_path) > 10000:
                            return True
        except Exception as e:
            print(f"[GenAI gemini-3.1-flash-image-preview 실패 -> 다음 모델 시도] {e}")

        # 2순위: imagen-3.0-generate-002
        try:
            resp = client.models.generate_images(
                model="imagen-3.0-generate-002",
                prompt=prompt,
                config={"number_of_images": 1, "output_mime_type": "image/jpeg"},
            )
            images = getattr(resp, "generated_images", None) or []
            if images and getattr(images[0].image, "image_bytes", None):
                with open(out_path, "wb") as f:
                    f.write(images[0].image.image_bytes)
                if os.path.getsize(out_path) > 10000:
                    return True
        except Exception as e:
            print(f"[GenAI imagen-3.0-generate-002 실패 -> Pollinations 폴백] {e}")
    except Exception as e:
        print(f"[GenAI 초기화 실패 -> Pollinations 폴백] {e}")
    return False


def try_generate_with_pollinations(prompt, out_path):
    encoded = urllib.parse.quote(prompt, safe="")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width=1024&height=1024&nologo=true"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = resp.read()
            if len(data) > 10000:
                with open(out_path, "wb") as f:
                    f.write(data)
                return True
        except Exception as e:
            print(f"[Pollinations 재시도 {attempt + 1}/3] {e}")
            time.sleep(2 * (attempt + 1))
    return False


def ensure_all_comic_vs_images():
    if not os.path.exists(MATCHES_PATH):
        print(f"{MATCHES_PATH} 파일이 없습니다.")
        return []

    os.makedirs(VS_DIR, exist_ok=True)
    with open(MATCHES_PATH, "r", encoding="utf-8") as f:
        matches = json.load(f)

    generated = []
    for m in matches:
        match_id = m["id"]
        out_path = os.path.join(VS_DIR, f"{match_id}.jpg")
        if os.path.exists(out_path) and os.path.getsize(out_path) > 10000:
            print(f"[SKIP] 이미 존재함: {out_path} ({os.path.getsize(out_path):,} bytes)")
            continue

        prompt = build_prompt(m["car_a_en"], m["car_b_en"])
        print(f"[GEN] 마블 코믹스 일러스트 생성 시작: {match_id}")
        ok = try_generate_with_genai(prompt, out_path)
        if not ok:
            ok = try_generate_with_pollinations(prompt, out_path)

        if ok and os.path.exists(out_path):
            print(f"[OK] 생성 완료: {out_path} ({os.path.getsize(out_path):,} bytes)")
            generated.append(out_path)
        else:
            print(f"[FAIL] 생성 실패: {match_id}")

    return generated


if __name__ == "__main__":
    ensure_all_comic_vs_images()
