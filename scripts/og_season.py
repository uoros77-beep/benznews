# -*- coding: utf-8 -*-
"""benznews.net 메인페이지 카톡 공유 그림(og:image) 자동 생성

- 매일 한 번(GitHub Actions) 오늘 날짜(한국 시간)를 보고 그림을 다시 만듭니다.
- 달이 바뀌면 "N월 프로모션"으로, 명절·기념일 기간에는 그 분위기로 바뀝니다.
  * 12월 한 달: 크리스마스 (눈 · 트리 · Merry Christmas)
  * 1월 1일 ~ 15일: 새해 (Happy New Year)
  * 설 · 추석: 아래 HOLIDAYS 표의 기간 (해마다 한 줄씩 추가)
- 그림이 같으면 커밋하지 않습니다.

사용: python scripts/og_season.py [--date 2026-12-03] [--out og/index.jpg]
"""
import argparse, datetime as dt, math, os, random, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSET = os.path.join(ROOT, 'og', 'assets')
W, H = 1200, 630
KST = dt.timezone(dt.timedelta(hours=9))

# 설 · 추석 기간 (보여줄 시작일, 마지막 날) · 연휴 날짜는 정부 월력요항 기준
HOLIDAYS = [
    ('seollal', dt.date(2027, 2, 1), dt.date(2027, 2, 9)),    # 2027 설 연휴 2/6~2/9 (설날 2/7)
    ('chuseok', dt.date(2027, 9, 8), dt.date(2027, 9, 16)),   # 2027 추석 연휴 9/14~9/16 (추석 9/15)
]

# 글자 위에는 눈송이를 찍지 않음 (제목 · 부제 · 이름 · 주소)
TEXT_BOX = [(50, 50, 560, 410), (60, 495, 520, 595), (940, 548, 1150, 596)]
SKY = (143, 211, 230)
BLUE = (69, 147, 252)
WHITE = (255, 255, 255)


def font(kind, size):
    cands = {
        'bold': ['/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'],
        'reg': ['/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'],
        'script': ['/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf',
                   '/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf'],
    }[kind]
    for p in cands:
        if not os.path.exists(p):
            continue
        if not p.endswith('.ttc'):
            return ImageFont.truetype(p, size)
        for i in range(10):  # 한국어(KR) 글꼴을 이름으로 찾음
            try:
                f = ImageFont.truetype(p, size, index=i)
            except OSError:
                break
            if 'KR' in f.getname()[0]:
                return f
        return ImageFont.truetype(p, size, index=1)
    if kind == 'script':
        return font('reg', size)
    raise SystemExit('font missing: ' + kind)


def theme(d):
    for k, a, b in HOLIDAYS:
        if a <= d <= b:
            return k
    if d.month == 12:
        return 'xmas'
    if d.month == 1 and d.day <= 15:
        return 'newyear'
    return None


def glow(base, xy, r, color, alpha):
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).ellipse((xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r), fill=color + (alpha,))
    base.alpha_composite(lay.filter(ImageFilter.GaussianBlur(r * .45)))


def background():
    im = Image.new('RGBA', (W, H), (10, 15, 21, 255))
    px = im.load()
    for y in range(H):
        for x in range(0, W, 2):
            t = (x / W) * .55 + (y / H) * .45
            c = (int(14 - 6 * t), int(21 - 8 * t), int(30 - 10 * t), 255)
            px[x, y] = c
            if x + 1 < W:
                px[x + 1, y] = c
    glow(im, (880, 330), 380, BLUE, 34)
    glow(im, (160, 120), 260, SKY, 14)
    return im


def snow(im, seed, n, big=True, area=(0, 0, W, H)):
    rnd = random.Random(seed)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for _ in range(n):
        x = rnd.uniform(area[0], area[2]); y = rnd.uniform(area[1], area[3])
        r = rnd.choice([1.2, 1.6, 2.0, 2.4, 3.0]); a = rnd.randint(90, 220)
        if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in TEXT_BOX):
            continue
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, a))
    im.alpha_composite(lay)
    if big:  # 초점 나간 큰 눈송이
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
        for _ in range(14):
            x = rnd.uniform(area[0], area[2]); y = rnd.uniform(area[1], area[3]); r = rnd.uniform(5, 9)
            d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rnd.randint(40, 90)))
        im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(2.2)))


def sparkle(d, x, y, s, a=230, col=WHITE):
    d.polygon([(x, y - s), (x + s * .22, y - s * .22), (x + s, y), (x + s * .22, y + s * .22),
               (x, y + s), (x - s * .22, y + s * .22), (x - s, y), (x - s * .22, y - s * .22)], fill=col + (a,))


def tree(im, x, y, h):
    """작은 크리스마스 트리 (사이트 인사 카드와 같은 모양)"""
    s = h / 52.0
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    P = lambda pts: [(x + px * s, y + py * s) for px, py in pts]
    d.polygon(P([(22, 4), (34, 20), (28, 20), (37, 32), (30, 32), (40, 44), (4, 44), (14, 32), (7, 32), (16, 20), (10, 20)]), fill=(30, 91, 69, 255))
    d.polygon(P([(22, 4), (34, 20), (28, 20), (37, 32), (30, 32), (40, 44), (22, 44)]), fill=(22, 74, 56, 255))
    d.rectangle(P([(19, 44), (25, 51)]), fill=(90, 70, 54, 255))
    sparkle(d, x + 22 * s, y + 1.5 * s, 4.2 * s, 255)
    for (cx, cy, c) in [(17, 19, SKY), (27, 27, WHITE), (14, 33, WHITE), (30, 38, SKY), (21, 36, (215, 227, 232)), (24, 15, WHITE)]:
        r = 1.7 * s; d.ellipse((x + cx * s - r, y + cy * s - r, x + cx * s + r, y + cy * s + r), fill=c + (255,))
    im.alpha_composite(lay)


def pouch(im, x, y, h):
    """복주머니 (설) · 남색 + 하늘색 테두리"""
    s = h / 52.0
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((x + 4 * s, y + 14 * s, x + 44 * s, y + 52 * s), fill=(31, 63, 122, 255), outline=SKY + (255,), width=max(2, int(2 * s)))
    d.polygon([(x + 14 * s, y + 16 * s), (x + 34 * s, y + 16 * s), (x + 30 * s, y + 6 * s), (x + 18 * s, y + 6 * s)], fill=(31, 63, 122, 255), outline=SKY + (255,))
    d.rectangle((x + 13 * s, y + 13 * s, x + 35 * s, y + 18 * s), fill=WHITE + (255,))
    d.ellipse((x + 19 * s, y + 26 * s, x + 29 * s, y + 36 * s), outline=WHITE + (230,), width=max(2, int(1.6 * s)))
    im.alpha_composite(lay)


def moon(im, cx, cy, r):
    glow(im, (cx, cy), int(r * 2.2), (220, 235, 245), 46)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(236, 243, 247, 255))
    for (dx, dy, rr, a) in [(-.3, -.2, .18, 26), (.25, .1, .22, 20), (-.05, .38, .12, 22)]:
        d.ellipse((cx + dx * r - rr * r, cy + dy * r - rr * r, cx + dx * r + rr * r, cy + dy * r + rr * r), fill=(190, 205, 215, a))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(.6)))


def fireworks(im, seed):
    rnd = random.Random(seed)
    lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for (cx, cy, R, col) in [(1010, 96, 74, SKY), (870, 60, 46, WHITE), (1135, 190, 40, (155, 109, 255))]:
        for k in range(26):
            ang = k / 26 * 2 * math.pi + rnd.uniform(-.05, .05)
            r0, r1 = R * .28, R * rnd.uniform(.8, 1.05)
            d.line((cx + math.cos(ang) * r0, cy + math.sin(ang) * r0, cx + math.cos(ang) * r1, cy + math.sin(ang) * r1), fill=col + (150,), width=2)
            d.ellipse((cx + math.cos(ang) * r1 - 2, cy + math.sin(ang) * r1 - 2, cx + math.cos(ang) * r1 + 2, cy + math.sin(ang) * r1 + 2), fill=col + (230,))
    im.alpha_composite(lay.filter(ImageFilter.GaussianBlur(.4)))


def paste_car(im, path, x, y, w):
    car = Image.open(path).convert('RGBA')
    car = car.resize((w, round(car.height * w / car.width)), Image.LANCZOS)
    sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((x + w * .08, y + car.height * .86, x + w * .94, y + car.height * 1.02), fill=(0, 0, 0, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    im.alpha_composite(car, (int(x), int(y)))


def pill(d, x, y, text, f, bg, fg):
    tw = d.textlength(text, font=f); h = 46
    d.rounded_rectangle((x, y, x + tw + 36, y + h), radius=10, fill=bg)
    d.text((x + 18, y + h / 2), text, font=f, fill=fg, anchor='lm')
    return x + tw + 36


def render(d, headline=None, sub=None, badge=None, kind='auto'):
    th = theme(d) if kind == 'auto' else kind
    im = background()
    if th == 'chuseok':
        moon(im, 1030, 150, 92)
    if th == 'newyear':
        fireworks(im, d.year)
    paste_car(im, os.path.join(ASSET, 'car_back.png'), 690, 78, 495)
    paste_car(im, os.path.join(ASSET, 'car_front.png'), 575, 222, 585)
    if th == 'xmas':
        fl = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(fl).rectangle((0, 560, W, H), fill=(255, 255, 255, 26))
        im.alpha_composite(fl.filter(ImageFilter.GaussianBlur(28)))
    dr = ImageDraw.Draw(im)
    m = d.month
    badge = badge or f'{m}월 프로모션'
    x2 = pill(dr, 64, 64, badge, font('bold', 22), SKY + (255,), (8, 26, 34, 255))
    acc = {'xmas': ('script', 'Merry Christmas'), 'newyear': ('script', f'Happy New Year {d.year}'),
           'seollal': ('kr', '즐거운 설 보내세요'), 'chuseok': ('kr', '풍성한 한가위 보내세요')}.get(th)
    if acc:
        ax = x2 + 18
        if th == 'xmas':
            tree(im, ax, 60, 50); ax += 48
        elif th == 'seollal':
            pouch(im, ax, 60, 48); ax += 50
        if acc[0] == 'script':
            dr.text((ax + 4, 88), acc[1], font=font('script', 36), fill=WHITE + (255,), anchor='lm')
        else:
            dr.text((ax + 4, 88), acc[1], font=font('bold', 27), fill=WHITE + (255,), anchor='lm')
    lines = (headline or f'벤츠 {m}월\n차종별 최종가').split('\n')
    fb = font('bold', 80)
    for i, t in enumerate(lines[:2]):
        dr.text((60, 138 + i * 100), t, font=fb, fill=WHITE + (255,))
    dr.text((64, 360), sub or '전 차종 할인 · 최종가 한눈에', font=font('reg', 28), fill=(197, 207, 214, 255))
    pf = Image.open(os.path.join(ASSET, 'profile.png')).convert('RGBA').resize((86, 86), Image.LANCZOS)
    im.alpha_composite(pf, (64, 500))
    dr.text((168, 518), '벤속남 김대진 팀장', font=font('bold', 27), fill=WHITE + (255,))
    dr.text((168, 556), '메르세데스-벤츠 모터원 고양 전시장', font=font('reg', 21), fill=(170, 181, 189, 255))
    dr.text((1136, 572), 'benznews.net', font=font('bold', 26), fill=SKY + (255,), anchor='rm')
    if th == 'xmas':
        snow(im, d.year * 100 + 12, 150)
    elif th == 'newyear':
        snow(im, d.year * 100 + 1, 45, big=False)
        dd = ImageDraw.Draw(im)
        for (sx, sy, ss) in [(760, 40, 9), (1160, 70, 7), (930, 150, 6), (700, 120, 5)]:
            sparkle(dd, sx, sy, ss)
    elif th in ('seollal', 'chuseok'):
        dd = ImageDraw.Draw(im); rnd = random.Random(d.year)
        for _ in range(26):
            sparkle(dd, rnd.uniform(640, 1190), rnd.uniform(14, 230), rnd.uniform(2, 5), rnd.randint(120, 230))
    return im.convert('RGB'), th


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date'); ap.add_argument('--out', default=os.path.join(ROOT, 'og', 'index.jpg'))
    ap.add_argument('--headline'); ap.add_argument('--sub'); ap.add_argument('--badge')
    ap.add_argument('--kind', default='auto')
    a = ap.parse_args()
    d = dt.date.fromisoformat(a.date) if a.date else dt.datetime.now(KST).date()
    img, th = render(d, a.headline.replace('\\n', '\n') if a.headline else None, a.sub, a.badge, a.kind)
    tmp = a.out + '.tmp.jpg'
    img.save(tmp, 'JPEG', quality=88, optimize=True, progressive=True)
    if os.path.exists(a.out) and open(a.out, 'rb').read() == open(tmp, 'rb').read():
        os.remove(tmp); print('unchanged', d, th); return
    os.replace(tmp, a.out); print('updated', d, th, a.out)


if __name__ == '__main__':
    main()
