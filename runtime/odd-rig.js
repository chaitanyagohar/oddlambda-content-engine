var OddMotion = (() => {
  var __defProp = Object.defineProperty;
  var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
  var __getOwnPropNames = Object.getOwnPropertyNames;
  var __hasOwnProp = Object.prototype.hasOwnProperty;
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, { get: all[name], enumerable: true });
  };
  var __copyProps = (to, from, except, desc) => {
    if (from && typeof from === "object" || typeof from === "function") {
      for (let key of __getOwnPropNames(from))
        if (!__hasOwnProp.call(to, key) && key !== except)
          __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
    }
    return to;
  };
  var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);
  var machine_exports = {};
  __export(machine_exports, {
    machine: () => machine
  });
  const clamp = (x) => Math.min(1, Math.max(0, x));
  const smooth = (x) => clamp(x) ** 2 * (3 - 2 * clamp(x));
  function machine(c, portrait, heading, labels, frame, count, t, logo, dark = true, accent = "#ff592a", pace = 1, film = false) {
    const H = portrait ? 1920 : 1350, W = 1080, Z = portrait ? 188 : 86, bottom = portrait ? 1580 : 1264;
    const ink = dark ? "#faf8f1" : "#191b1e", muted = dark ? "#a5a8ae" : "#54585e", edge = dark ? "#37393e" : "#c3c2bd";
    const a = frame % 7, q = clamp(t * pace), play = portrait ? t : 1;
    const grad = (x, y, X, Y, arr) => {
      const g = c.createLinearGradient(x, y, X, Y);
      arr.forEach((s, i) => g.addColorStop(i / (arr.length - 1), s));
      return g;
    };
    const text = (s, x, y, size2, color, w = 900, mono = false, align = "left") => {
      c.font = (mono ? "500 " : "bold ") + size2 + "px " + (mono ? "OLMono,monospace" : "OLHeavy,Arial,sans-serif");
      c.fillStyle = color;
      c.textAlign = align;
      c.fillText(s, x, y, w);
    };
    const line = (points, color, width = 2) => {
      c.beginPath();
      points.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y));
      c.strokeStyle = color;
      c.lineWidth = width;
      c.stroke();
    };
    const disk = (x, y, r, s) => {
      c.fillStyle = s;
      c.beginPath();
      c.arc(x, y, r, 0, Math.PI * 2);
      c.fill();
    };
    const rect = (x, y, w, h, r, s) => {
      c.fillStyle = s;
      c.beginPath();
      c.roundRect(x, y, w, h, r);
      c.fill();
    };
    c.save();
    c.lineJoin = "round";
    c.lineCap = "round";
    const bg = c.createRadialGradient(388, H * 0.52, 32, 450, H * 0.5, 850);
    bg.addColorStop(0, dark ? "#30323a" : "#fffdf7");
    bg.addColorStop(0.63, dark ? "#131418" : "#eeede8");
    bg.addColorStop(1, dark ? "#08090c" : "#d9d8d3");
    c.fillStyle = bg;
    c.fillRect(0, 0, W, H);
    const center = portrait ? 982 : 795;
    for (let y = Z + 108; y < bottom - 50; y += 32) for (let x = 24; x < W; x += 32) disk(x, y, 1.1, dark ? "#ffffff19" : "#1e202719");
    if (logo) c.drawImage(logo, 76, Z - 20, 271, 39);
    text(film ? "SYSTEMS   /   001" : "SYSTEMS   /   " + String(frame + 1).padStart(2, "0"), 963, Z + 13, 25, ink, 470, true, "right");
    line([[78, Z + 60], [963, Z + 60]], edge);
    const pre = film ? "ORDER FLOW    +    DEMO" : "ODDLAMBDA    /    LAB";
    disk(87, Z + 111, 8, accent);
    text(pre, 112, Z + 119, 22, muted, 620, true);
    let size = portrait ? 114 : 107, lines = [];
    const wrap = () => {
      c.font = "bold " + size + "px OLHeavy,Arial,sans-serif";
      lines = [];
      for (const part of heading.split("\n")) {
        let l = "";
        for (const w of part.split(" ")) {
          if (l && c.measureText(l + " " + w).width > 884) {
            lines.push(l);
            l = w;
          } else l += (l ? " " : "") + w;
        }
        lines.push(l);
      }
    };
    do {
      wrap();
      if (lines.length * size <= (portrait ? 251 : 224) || size < 42) break;
      size -= 4;
    } while (true);
    const base = Z + 159 + size * 0.77;
    for (const [k, l] of lines.entries()) {
      const h = smooth(q * 5.3 - 0.36 * k + 0.42);
      c.save();
      c.beginPath();
      c.rect(60, base + k * size * 0.99 - size * 0.78, 950, size * 1.03);
      c.clip();
      text(l, 71, base + k * size * 0.99 + (1 - h) * size, size, k === 1 && dark ? accent : ink, 892);
      c.restore();
    }
    if (!film && [1, 4].includes(a)) {
      const mid = center + 25;
      for (let j = 0; j < 3; j++) {
        const x = 104, y = mid + (j - 1) * (portrait ? 235 : 192);
        const u = smooth(q * 3.6 - j * 0.57 + 0.2), o = j === 1 ? accent : dark ? "#32343b" : "#ffffff";
        c.save();
        c.translate((j % 2 ? -1 : 1) * (1 - u) * 400, 0);
        c.globalAlpha = u;
        rect(x, y - 74, 841, 148, 27, o);
        const tint = j === 1 ? "#101216" : ink;
        text("0" + (j + 1), x + 36, y + 11, 31, tint, 90, true);
        text(labels[j] || "\u2014", x + 156, y + 22, 64, tint, 545);
        for (let k = 0; k < 5; k++) rect(856 + 10 * k, y - Math.sin(t * 8 + k) * 8 - 15, 5, 30, 3, tint);
        c.restore();
      }
    } else if (!film && a === 2) {
      const mid = center + 8;
      for (let j = 0; j < 3; j++) {
        const x = [265, 754, 460][j], y = mid + [-196, -60, 215][j], i = (j + 1) % 3;
        const X = [265, 754, 460][i], Y = mid + [-196, -60, 215][i];
        line([[x, y], [X, Y]], edge, 6);
        const u = clamp(t * 3 - j);
        line([[x, y], [x + (X - x) * u, y + (Y - y) * u]], accent, 6);
        disk(x + (X - x) * u, y + (Y - y) * u, 14, accent);
      }
      for (let j = 0; j < 3; j++) {
        const x = [265, 754, 460][j], y = mid + [-196, -60, 215][j];
        disk(x, y, 148, edge);
        disk(x, y, 144, dark ? "#17181b" : "#fff");
        text("0" + (j + 1), x, y - 31, 24, muted, 120, true, "center");
        text(labels[j] || "\u2014", x, y + 25, 37, ink, 242, false, "center");
      }
    } else if (film && portrait && [1, 2, 4, 5].includes(a)) {
      const C = 478, M = center - 18, k = smooth(q * 2);
      const ticket = (x, y, r, n, tag, light, amt = 1) => {
        c.save();
        c.translate(x, y);
        c.rotate(r);
        c.scale(amt, amt);
        const paper = light ? "#f7f4eb" : "#202227", label = light ? "#171820" : "#fffdf5";
        c.shadowColor = "#000b";
        c.shadowBlur = 44;
        c.shadowOffsetY = 24;
        c.beginPath();
        c.moveTo(-293, -154);
        c.lineTo(293, -154);
        c.quadraticCurveTo(312, -154, 312, -135);
        c.lineTo(312, -24);
        c.arc(312, 0, 24, -Math.PI / 2, Math.PI / 2, true);
        c.lineTo(312, 134);
        c.quadraticCurveTo(312, 154, 292, 154);
        c.lineTo(-292, 154);
        c.quadraticCurveTo(-312, 154, -312, 134);
        c.lineTo(-312, 24);
        c.arc(-312, 0, 24, Math.PI / 2, Math.PI * 1.5, true);
        c.lineTo(-312, -134);
        c.quadraticCurveTo(-312, -154, -293, -154);
        c.fillStyle = paper;
        c.fill();
        c.shadowColor = "transparent";
        c.strokeStyle = light ? "#eeeade" : "#55585f";
        c.stroke();
        text(tag, -261, -88, 25, label, 460, true);
        text(n, -267, 25, 98, label, 417);
        c.setLineDash([7, 9]);
        line([[-261, 64], [255, 64]], light ? "#93938e" : "#6c6f72", 2);
        c.setLineDash([]);
        text("DEMO SHOP     /     01 ITEM", -259, 118, 23, label, 471, true);
        for (let j = 0; j < 23; j++) rect(142 + j * 5, -111, j % 3 === 0 ? 4 : 1.7, 141, 0, label);
        disk(244, 110, 12, accent);
        c.restore();
      };
      if (a === 1) {
        ticket(C, M + 135 + (1 - k) * 220, 0.075 - 0.13 * k, "#41", "ORDER   /   SAVED", true);
        const u = smooth(q * 1.58), v = smooth((q - 0.5) * 3.3);
        line([[C, M - 40], [C, M - 285]], "#56565d", 4);
        c.setLineDash([4, 14]);
        line([[C, M - 215], [C, M - 310]], "#a6a8ad", 4);
        c.setLineDash([]);
        for (let i = 0; i < 26; i++) {
          const x = C + Math.sin(i * 15) * v * 234, y = M - 36 - u * 162 + v * Math.cos(i * 33) * 98;
          c.globalAlpha = 1 - v;
          rect(x - 26, y, 52, 7, 3, accent);
        }
        c.globalAlpha = 1;
        c.save();
        c.translate(C, M - 193);
        c.rotate(v * Math.PI * 0.75);
        c.scale(v, v);
        disk(0, 0, 47, accent);
        line([[-20, 0], [20, 0]], "#151619", 9);
        line([[0, -20], [0, 20]], "#151619", 9);
        c.restore();
        text("PHONE", C, M - 329, 27, muted, 360, true, "center");
      }
      if (a === 2 || a === 4) {
        const u = smooth(q * 1.85);
        const same = a === 4;
        ticket(C - 20 * u, M - 156 * u, -0.06 * u, same ? "A17" : "01", "ORIGINAL REQUEST", false, 0.98);
        ticket(C + 42 * u, M + 169 * u + 600 * (1 - u), 0.049 * u, same ? "A17" : "02", "RETRY", true, 0.98);
        if (same) {
          const p = smooth(3 * q - 1.58);
          c.globalAlpha = p;
          line([[277, M - 192], [112, M - 192], [112, M + 160], [290, M + 160]], accent, 5);
          disk(112, M, 27, accent);
          line([[100, M - 5], [124, M - 5]], "#17181a", 4);
          line([[100, M + 5], [124, M + 5]], "#17181a", 4);
          c.globalAlpha = 1;
        }
      }
      if (a === 5) {
        const p = smooth(q * 2.5), v = smooth((q - 0.41) * 2.2);
        for (let j = 0; j < 3; j++) {
          const r = 100 + (360 * t + j * 118) % 355;
          c.strokeStyle = accent + "4f";
          c.lineWidth = 2;
          c.beginPath();
          c.arc(C, M, r, 0, Math.PI * 2);
          c.stroke();
        }
        ticket(C, M - 470 * (1 - p), -0.24 + 0.18 * p, "#41", "RECEIPT   /   REPLAY", true, 0.7 + 0.43 * p);
        c.save();
        c.translate(C + 125, M + 166);
        c.rotate(-0.14);
        c.scale(v * (1 + 0.23 * Math.sin(v * Math.PI)), v * (1 + 0.23 * Math.sin(v * Math.PI)));
        rect(-182, -44, 364, 88, 10, accent);
        text("SAME ORDER", 0, 16, 44, "#131416", 320, true, "center");
        c.restore();
      }
    } else {
      const slide = smooth(q * 1.65), zoom = portrait ? 1 : 0.86;
      const theta = [-0.62, -0.93, -0.39, -0.62, -0.92, -0.23, -0.61][a] + (0.25 - 0.5 * play);
      const s = Math.sin(theta), b = Math.cos(theta), e = [0.54, 0.46, 0.36, 0.58, 0.52, 0.73, 0.54][a] + 0.036 * Math.sin(t * 3.14);
      const dy = Math.sqrt(1 - e * e), sep = portrait ? [0.88 - 0.59 * slide, 0.28 + 0.61 * slide, 0.2, slide, 0.38, 0.2 + 0.48 * slide, 0.88 - 0.7 * slide][a] : 0.97;
      const move = portrait ? [1.07 - 0.1 * slide, 1 - 0.09 * slide, 0.94, 1, 0.96, 0.96, 1 + 0.08 * slide][a] : 1;
      const sc = zoom * move, X = portrait ? 480 : 465, Y = center + (portrait ? 0 : 4) + 12 * Math.sin(t * 3.14);
      const xy = (x, y, z) => [X + sc * (b * x - s * y), Y + sc * ((s * x + b * y) * e - z * dy)];
      const plane = (z, fn, x = 0, y = 0) => {
        const [u, v] = xy(x, y, z);
        c.save();
        c.transform(sc * b, sc * s * e, -sc * s, sc * b * e, u, v);
        fn();
        c.restore();
      };
      const metal = ["#525560", "#dadde3", "#868b96", "#35383f", "#191a1e", "#7f828b", "#484a50", "#0b0b0c"];
      const core = [accent, "#ffbb84", accent, "#cd380b", accent, "#ff9651", accent];
      const black = ["#16191c", "#42444c", "#17191f", "#505256", "#1a1b20", "#07080a"];
      const slab = (z, rad, thick, colors, surface, r = 48) => {
        const fill = grad(-rad, -rad * 0.5, rad, rad * 0.52, colors);
        for (let u = thick; u > 0; u -= 2) plane(z - u, () => rect(-rad, -rad, rad * 2, rad * 2, r, u > thick - 2 ? "#0b0d10" : fill));
        plane(z, () => {
          rect(-rad, -rad, rad * 2, rad * 2, r, grad(-rad, 0, rad, rad, ["#ffffff", "#5b606d", "#dbdde2", "#202125"]));
          rect(-rad + 3, -rad + 3, rad * 2 - 6, rad * 2 - 6, r - 2, grad(-rad, -rad, rad, rad, surface));
        });
      };
      const screws = (u) => {
        for (const x of [-u, u]) for (const y of [-u, u]) {
          disk(x, y, 12, "#08090b");
          disk(x, y, 9, grad(x - 6, y - 6, x + 6, y + 6, ["#ddd", "#303139", "#a8a9ad"]));
          line([[x - 4, y + 4], [x + 4, y - 4]], "#111217", 3);
        }
      };
      const glow = (x, y, r) => {
        const g = c.createRadialGradient(x, y, 0, x, y, r);
        g.addColorStop(0, accent + "aa");
        g.addColorStop(1, accent + "00");
        disk(x, y, r, g);
      };
      const L = 72 + sep * 181;
      plane(-L - 68, () => {
        const g = c.createRadialGradient(0, 0, 8, 0, 0, 347);
        g.addColorStop(0, "#000000c9");
        g.addColorStop(1, "#00000000");
        disk(0, 0, 347, g);
        for (let i = 0; i < 72; i++) {
          const u = i * Math.PI / 36;
          line([[318 * Math.cos(u), 318 * Math.sin(u)], [(i % 6 ? 325 : 343) * Math.cos(u), (i % 6 ? 325 : 343) * Math.sin(u)]], i % 6 ? muted + "60" : muted, 2);
        }
      });
      for (const d of [-1, 1]) {
        const pts = [xy(0, d * 810, 0), xy(0, d * 560, 0), xy(d * 65, d * 494, 0), xy(d * 65, 0, 0)];
        line(pts, muted + "57", 3);
        c.setLineDash([75, 425]);
        c.lineDashOffset = -650 * t - d * 140;
        line(pts, accent, 6);
        c.setLineDash([]);
        c.lineDashOffset = 0;
      }
      for (const x of [-165, 165]) for (const y of [-165, 165]) {
        c.setLineDash([5, 9]);
        line([xy(x, y, -L), xy(x, y, L)], muted + "90", 2);
        c.setLineDash([]);
      }
      slab(-L, 223, 38, metal, black);
      plane(-L, () => {
        screws(183);
        for (let d = -7; d <= 7; d++) {
          for (const side of [-1, 1]) {
            line([[d * 19, side * 90], [d * 19, side * 115], [d * 22, side * 135], [d * 22, side * 168]], "#838893", 2);
            rect(d * 22 - 6, side * 172 - 8, 12, 17, 2, "#f6b465");
          }
          line([[-190, d * 19], [190, d * 19]], "#62666e", 2);
        }
        rect(-114, -114, 228, 228, 22, "#101114");
        screws(90);
        for (let j = -4; j <= 4; j++) for (let k = -4; k <= 4; k++) disk(16 * j, 16 * k, 4, "#f3c488");
      });
      for (let j = -6; j <= 6; j++) {
        const p = xy(j * 26, 224, -L - 15);
        line([p, xy(j * 26, 224, -L - 30)], "#101116", 8 * sc);
      }
      const gZ = 12 + Math.sin(t * 6) * 3;
      plane(gZ - 35, () => glow(0, 0, 340));
      slab(gZ, 183, 31, core, [accent, "#ff9054", accent, "#a6300b"], 35);
      plane(gZ, () => {
        for (let k = 0; k < 3; k++) {
          c.strokeStyle = "#fff5dc9c";
          c.lineWidth = 2;
          c.beginPath();
          c.roundRect(-165 + k * 6, -165 + k * 6, 330 - k * 12, 330 - k * 12, 26);
          c.stroke();
        }
        rect(-117, -117, 234, 234, 31, "#1d1614");
        for (let j = -4; j <= 4; j++) for (const side of [-1, 1]) rect(j * 20 - 4, side * 134 - 6, 8, 12, 2, "#fff1d5");
        text(film ? "A17" : "01", 0, 29, 94, "#fff9f1", 203, false, "center");
        text(film ? "RETRY KEY" : "PROCESS", 0, 72, 19, accent, 165, true, "center");
      });
      const lid = L + 18;
      slab(lid - 23, 207, 11, black, black);
      slab(lid, 219, 24, metal, ["#eaebec", "#bcbfc6", "#f1f2f4", "#95999f", "#d8dadd"]);
      plane(lid, () => {
        screws(180);
        for (let j = -8; j <= 8; j++) {
          rect(-152, j * 16 - 5, 44, 8, 4, "#4d5057");
          rect(-152, j * 16 - 4, 44, 4, 2, "#121419");
        }
        rect(-84, -148, 237, 296, 22, grad(-80, -40, 154, 124, ["#101012", "#272931", "#101115"]));
        for (let j = 0; j < 21; j++) rect(-54 + j * 8, 75, j % 3 === 0 ? 5 : 2, 29, 0, "#d2d3d6");
        text(film ? a === 5 || a === 6 ? "#41" : "A17" : "OL", 34, 26, 100, "#ffffff", 193, false, "center");
        for (let j = 0; j < 3; j++) disk(-44 + j * 26, -103, 7, j === Math.floor(t * 5) % 3 ? accent : "#555960");
        disk(117, -103, 9, accent);
        glow(117, -103, 41);
      });
      const info = labels.filter(Boolean).slice(0, 3);
      const anchor = [lid, gZ, -L];
      for (let i = 0; i < info.length; i++) {
        const u = smooth(q * 3.4 - i * 0.46 + 0.16);
        if (!u) continue;
        const [x, y] = xy(153, 153, anchor[i]);
        const x2 = 802, y2 = Y + (i - 1) * (portrait ? 187 : 159);
        c.save();
        c.globalAlpha = u;
        line([[x, y], [x + 28, y], [x2 - 22, y2], [x2 + 8, y2]], dark ? "#c9c9cf" : "#6b6e74", 1.8);
        disk(x, y, 9, "#15171c");
        disk(x, y, 5, accent);
        text("0" + (i + 1), x2 + 16, y2 + 5, 21, dark ? accent : muted, 100, true);
        text(info[i], x2 - 18, y2 + 44, 28, ink, 229);
        c.restore();
      }
    }
    const footer = film ? ["REQUEST  01     +     RETRY  02", "ORDER  #41     /     REPLY LOST", "ATTEMPT  02     /     SAME CART", "ONE KEY PER INTENDED ORDER", "A17     +     SAME DETAILS", "REPLAY     /     RECEIPT  #41", "IDEMPOTENCY    /    1 SAVED ORDER"][a] : count > 1 ? "FRAME  " + String(frame + 1).padStart(2, "0") + "    /    " + String(count).padStart(2, "0") : "ENGINEERING NOTES";
    const fy = bottom - 18;
    line([[78, fy - 59], [963, fy - 59]], edge, 2);
    line([[78, fy - 59], [78 + 885 * ((frame + t) / count), fy - 59]], accent, 5);
    text(footer, 78, fy, 25, ink, 730, true);
    for (let j = 0; j < 9; j++) rect(862 + j * 12, fy - 23, 6, 24, 1, j < Math.ceil(9 * (frame + t) / count) ? accent : muted + "77");
    c.restore();
  }
  return __toCommonJS(machine_exports);
})();
if(typeof module!=="undefined")module.exports=OddMotion;
