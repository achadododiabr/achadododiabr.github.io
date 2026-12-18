"""Gera um Reel 9:16 (1080x1920, 10 s) de um produto.
Uso: python reel.py pedido.json saida.mp4
pedido.json: {itemId, nome, preco, precoDe, desconto, nota, vendidos, imagem}
"""
import io, json, math, os, subprocess, sys, urllib.request
from PIL import Image, ImageDraw, ImageFont

W, H, FPS, DUR = 1080, 1920, 30, 10.0
FONTS = os.environ.get('FONT_DIR', 'fonts')
BG, OR, DK, YE, WH, GR = (255, 246, 241), (242, 84, 45), (42, 26, 20), (255, 216, 77), (255, 255, 255), (150, 130, 120)


def font(peso, tam):
    return ImageFont.truetype(os.path.join(FONTS, f'Poppins-{peso}.ttf'), tam)


def R(v):
    s = f'{float(v):,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
    return 'R$ ' + s


def ease(t):  # 0..1 -> 0..1 com leve "pulo" no fim
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def pop(t):
    t = max(0.0, min(1.0, t))
    return 1 + 0.25 * math.sin(t * math.pi) if t < 1 else 1.0


def quebra(d, txt, f, larg, maxl=2):
    pal, linhas, cur = txt.split(), [], ''
    for p in pal:
        tst = (cur + ' ' + p).strip()
        if d.textlength(tst, font=f) <= larg:
            cur = tst
        else:
            linhas.append(cur); cur = p
            if len(linhas) == maxl:
                break
    if len(linhas) < maxl and cur:
        linhas.append(cur)
    usadas = ' '.join(linhas)
    if len(usadas) < len(' '.join(pal)):
        while d.textlength(linhas[-1] + '...', font=f) > larg:
            linhas[-1] = linhas[-1].rsplit(' ', 1)[0]
        linhas[-1] += '...'
    return linhas


def pill(img, cx, cy, txt, f, fundo, cor, padx=34, pady=16, escala=1.0):
    d = ImageDraw.Draw(img)
    tw = d.textlength(txt, font=f)
    bb = f.getbbox(txt)
    th = bb[3] - bb[1]
    w, h = tw + padx * 2, th + pady * 2
    if escala != 1.0:
        tmp = Image.new('RGBA', (int(w), int(h)), (0, 0, 0, 0))
        pill(tmp, w / 2, h / 2, txt, f, fundo, cor, padx, pady)
        tmp = tmp.resize((max(1, int(w * escala)), max(1, int(h * escala))), Image.LANCZOS)
        img.alpha_composite(tmp, (int(cx - tmp.width / 2), int(cy - tmp.height / 2)))
        return
    d.rounded_rectangle((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), radius=h / 2, fill=fundo)
    d.text((cx, cy - bb[1] / 2 + 1), txt, font=f, fill=cor, anchor='mm')


def main(pedido, saida):
    x = json.load(open(pedido, encoding='utf-8'))
    src = x['imagem']
    if src.startswith('http'):
        req = urllib.request.Request(src, headers={'User-Agent': 'Mozilla/5.0'})
        prod = Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read()))
    else:
        prod = Image.open(src)
    prod = prod.convert('RGB')
    s = min(prod.size)
    prod = prod.crop(((prod.width - s) // 2, (prod.height - s) // 2, (prod.width - s) // 2 + s, (prod.height - s) // 2 + s))
    CARD = 820
    big = prod.resize((int(CARD * 1.12), int(CARD * 1.12)), Image.LANCZOS)
    mask = Image.new('L', (CARD, CARD), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, CARD - 1, CARD - 1), radius=56, fill=255)

    desc = int(float(x.get('desconto') or 0))
    nome = ' '.join(str(x['nome']).split())
    fHook, fTag, fNome = font('Bold', 74), font('Bold', 36), font('Medium', 46)
    fDe, fPreco, fInfo = font('Regular', 44), font('Bold', 150), font('Medium', 38)
    fCta1, fCta2, fOff = font('Bold', 70), font('Medium', 42), font('Bold', 52)

    base = Image.new('RGBA', (W, H), BG + (255,))
    dB = ImageDraw.Draw(base)
    dB.ellipse((W - 260, -200, W + 260, 300), fill=(255, 230, 220))
    dB.ellipse((-220, H - 520, 300, H + 40), fill=(255, 230, 220))
    linhasNome = quebra(dB, nome, fNome, 940)
    vend = int(float(x.get('vendidos') or 0))
    info = f"{x.get('nota', '')} de 5 estrelas  ·  +{vend:,}".replace(',', '.') + ' vendidos'

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', '-profile:v', 'high',
                           '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', saida], stdin=subprocess.PIPE)
    CY = 320  # topo do card
    for i in range(int(DUR * FPS)):
        t = i / FPS
        fr = base.copy()
        d = ImageDraw.Draw(fr)
        # gancho
        a = ease(t / 0.5)
        pill(fr, W / 2, 110 - (1 - a) * 80, 'ACHADO DO DIA', fTag, OR, WH)
        hook = 'Achei isso na Shopee' if t < 4.2 else ('Olha esse preço' if t < 7.4 else 'Quer o link?')
        d.text((W / 2, 225), hook, font=fHook, fill=DK, anchor='mm')
        # card com zoom lento
        z = 1.12 - 0.12 * (t / DUR)
        cs = int(big.width / 1.12 * z)
        im = big.resize((cs, cs), Image.BILINEAR) if cs != big.width else big
        off = (cs - CARD) // 2
        im = im.crop((off, off, off + CARD, off + CARD))
        ent = ease(t / 0.6)
        cy = CY + int((1 - ent) * 120)
        d.rounded_rectangle(((W - CARD) / 2 - 14, cy - 14, (W + CARD) / 2 + 14, cy + CARD + 14), radius=68, fill=WH)
        fr.paste(im, ((W - CARD) // 2, cy), mask)
        # selo de desconto
        if desc > 0 and t > 1.0:
            pill(fr, W - 205, cy + 70, f'-{desc}% OFF', fOff, YE, DK, escala=pop((t - 1.0) / 0.35))
        y = CY + CARD + 70
        # nome
        if t > 1.6:
            al = int(255 * ease((t - 1.6) / 0.4))
            for k, ln in enumerate(linhasNome):
                d.text((W / 2, y + k * 60), ln, font=fNome, fill=DK + (al,), anchor='mm')
        y += 60 * len(linhasNome) + 30
        # preço
        if t > 4.2:
            if desc > 0:
                de = 'de ' + R(x['precoDe'])
                d.text((W / 2, y + 10), de, font=fDe, fill=GR, anchor='mm')
                tw = d.textlength(de, font=fDe)
                d.line((W / 2 - tw / 2, y + 12, W / 2 + tw / 2, y + 12), fill=GR, width=4)
            sc = pop((t - 4.5) / 0.4) if t > 4.5 else 0.01
            if t > 4.5:
                txt = R(x['preco'])
                tw = d.textlength(txt, font=fPreco)
                tmp = Image.new('RGBA', (int(tw) + 40, 200), (0, 0, 0, 0))
                ImageDraw.Draw(tmp).text((tmp.width / 2, 100), txt, font=fPreco, fill=OR, anchor='mm')
                tmp = tmp.resize((max(1, int(tmp.width * sc)), max(1, int(tmp.height * sc))), Image.LANCZOS)
                fr.alpha_composite(tmp, (int(W / 2 - tmp.width / 2), int(y + 120 - tmp.height / 2)))
            if t > 5.2:
                d.text((W / 2, y + 240), info, font=fInfo, fill=GR, anchor='mm')
        # chamada final
        if t > 7.4:
            e = ease((t - 7.4) / 0.45)
            top = H - int(270 * e)
            d.rounded_rectangle((40, top, W - 40, top + 240), radius=60, fill=OR)
            d.text((W / 2, top + 90), 'Comenta QUERO', font=fCta1, fill=WH, anchor='mm')
            d.text((W / 2, top + 168), 'que eu te mando o link no direct', font=fCta2, fill=(255, 225, 214), anchor='mm')
        ff.stdin.write(fr.convert('RGB').tobytes())
    ff.stdin.close()
    if ff.wait() != 0:
        sys.exit('ffmpeg falhou')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
