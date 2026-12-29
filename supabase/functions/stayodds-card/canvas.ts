// The few parts of a web page's drawing canvas that the share card uses, on Skia (CanvasKit), the same drawing engine as
// Chrome. So assets/stayodds-share-card.js runs here unchanged and draws the same card without a browser.
// deno-lint-ignore-file no-explicit-any

type Skin = { CK: any; fonts: any; families: string[] };
const parseFont = (f: string) => {
  const m = f.match(/^(\d+)\s+([\d.]+)px/);
  return { weight: Number(m?.[1] || 400), size: Number(m?.[2] || 16) };
};

class Gradient {
  stops: [number, any][] = [];
  constructor(private CK: any, private p: number[]) {}
  addColorStop(at: number, c: string) {
    this.stops.push([at, colour(this.CK, c)]);
  }
  shader() {
    const [x0, y0, x1, y1] = this.p;
    return this.CK.Shader.MakeLinearGradient([x0, y0], [x1, y1], this.stops.map((s) => s[1]), this.stops.map((s) => s[0]), this.CK.TileMode.Clamp);
  }
}
function colour(CK: any, c: string) {
  const m = c.match(/^rgba?\(([^)]+)\)/);
  if (!m) return CK.parseColorString(c);
  const v = m[1].split(",").map((x) => Number(x.trim()));
  return CK.Color4f(v[0] / 255, v[1] / 255, v[2] / 255, v[3] ?? 1);
}

export class Picture {
  naturalWidth: number;
  naturalHeight: number;
  constructor(public sk: any) {
    this.naturalWidth = sk.width();
    this.naturalHeight = sk.height();
  }
}

export class Ctx {
  fillStyle: any = "#000000";
  strokeStyle: any = "#000000";
  lineWidth = 1;
  font = "400 16px Poppins";
  textBaseline = "alphabetic";
  imageSmoothingEnabled = true;
  imageSmoothingQuality = "low";
  private path: any;
  private widths = new Map<string, number>();
  constructor(private s: Skin, private c: any, private surface: any) {
    this.path = new s.CK.PathBuilder();
  }
  private paint(style: any, stroke = false) {
    const p = new this.s.CK.Paint();
    p.setAntiAlias(true);
    if (style instanceof Gradient) {
      const sh = style.shader();
      p.setShader(sh);
      sh.delete();
    } else p.setColor(colour(this.s.CK, style));
    if (stroke) {
      p.setStyle(this.s.CK.PaintStyle.Stroke);
      p.setStrokeWidth(this.lineWidth);
    }
    return p;
  }
  save() { this.c.save(); }
  restore() { this.c.restore(); }
  beginPath() { this.path.delete(); this.path = new this.s.CK.PathBuilder(); }
  moveTo(x: number, y: number) { this.path.moveTo(x, y); }
  lineTo(x: number, y: number) { this.path.lineTo(x, y); }
  arcTo(x1: number, y1: number, x2: number, y2: number, r: number) { this.path.arcToTangent(x1, y1, x2, y2, r); }
  closePath() { this.path.close(); }
  rect(x: number, y: number, w: number, h: number) { this.path.addRect(this.s.CK.XYWHRect(x, y, w, h)); }
  arc(x: number, y: number, r: number, _a: number, _b: number) { this.path.addOval(this.s.CK.XYWHRect(x - r, y - r, r * 2, r * 2)); }
  private withPath(f: (p: any) => void) { const p = this.path.snapshot(); f(p); p.delete(); }
  clip() { this.withPath((p) => this.c.clipPath(p, this.s.CK.ClipOp.Intersect, true)); }
  fill() { const p = this.paint(this.fillStyle); this.withPath((q) => this.c.drawPath(q, p)); p.delete(); }
  stroke() { const p = this.paint(this.strokeStyle, true); this.withPath((q) => this.c.drawPath(q, p)); p.delete(); }
  fillRect(x: number, y: number, w: number, h: number) {
    const p = this.paint(this.fillStyle);
    this.c.drawRect(this.s.CK.XYWHRect(x, y, w, h), p);
    p.delete();
  }
  createLinearGradient(x0: number, y0: number, x1: number, y1: number) { return new Gradient(this.s.CK, [x0, y0, x1, y1]); }
  drawImage(img: Picture, ...a: number[]) {
    const { CK } = this.s;
    const [sx, sy, sw, sh, dx, dy, dw, dh] = a.length === 8 ? a : [0, 0, img.naturalWidth, img.naturalHeight, a[0], a[1], a[2] ?? img.naturalWidth, a[3] ?? img.naturalHeight];
    const p = new CK.Paint();
    p.setAntiAlias(true);
    const from = CK.XYWHRect(sx, sy, sw, sh), to = CK.XYWHRect(dx, dy, dw, dh);
    if (dw < sw) {
      const mip = img.sk.makeCopyWithDefaultMipmaps();
      this.c.drawImageRectOptions(mip, from, to, CK.FilterMode.Linear, CK.MipmapMode.Linear, p);
      mip.delete();
    } else this.c.drawImageRectCubic(img.sk, from, to, 1 / 3, 1 / 3, p);
    p.delete();
  }
  private para(text: string) {
    const { CK, fonts, families } = this.s, { weight, size } = parseFont(this.font);
    const style = new CK.ParagraphStyle({
      textStyle: {
        color: this.fillStyle instanceof Gradient ? CK.BLACK : colour(CK, this.fillStyle),
        fontFamilies: families, fontSize: size, fontStyle: { weight: { value: weight } },
      },
      maxLines: 1,
    });
    const b = CK.ParagraphBuilder.MakeFromFontCollection(style, fonts);
    b.addText(text);
    const p = b.build();
    b.delete();
    p.layout(100000);
    return p;
  }
  measureText(text: string) {
    const k = this.font + "|" + text;
    let w = this.widths.get(k);
    if (w === undefined) {
      const p = this.para(text);
      w = p.getMaxIntrinsicWidth() as number;
      p.delete();
      this.widths.set(k, w);
    }
    return { width: w };
  }
  fillText(text: string, x: number, y: number) {
    const p = this.para(text);
    const up = this.textBaseline === "middle" ? parseFont(this.font).size * 0.25 : 0; // the middle of the em box, as Chrome has it for Poppins
    this.c.drawParagraph(p, x, y + up - p.getAlphabeticBaseline());
    p.delete();
  }
  getImageData(x: number, y: number, w: number, h: number) {
    const { CK } = this.s;
    this.surface.flush();
    return { data: this.c.readPixels(x, y, { width: w, height: h, colorType: CK.ColorType.RGBA_8888, alphaType: CK.AlphaType.Unpremul, colorSpace: CK.ColorSpace.SRGB }) as Uint8Array };
  }
}

export class Canvas {
  width = 300;
  height = 150;
  private surface: any = null;
  private ctx: Ctx | null = null;
  constructor(private s: Skin) {}
  getContext(_kind: string, _o?: unknown) {
    if (!this.ctx) {
      this.surface = this.s.CK.MakeSurface(this.width, this.height);
      this.ctx = new Ctx(this.s, this.surface.getCanvas(), this.surface);
    }
    return this.ctx;
  }
  encode(kind: "jpeg" | "png"): Uint8Array {
    const { CK } = this.s;
    this.surface.flush();
    const img = this.surface.makeImageSnapshot();
    const out = img.encodeToBytes(kind === "png" ? CK.ImageFormat.PNG : CK.ImageFormat.JPEG, 92);
    img.delete();
    return out;
  }
  free() {
    this.surface?.delete();
    this.surface = null;
    this.ctx = null;
  }
}
