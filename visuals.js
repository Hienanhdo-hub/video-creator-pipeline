const Studio = (() => {
  const canvas = document.getElementById("screen"),
    ctx = canvas.getContext("2d", { alpha: false });
  const W = 540,
    H = 960,
    C = {
      ink: "#101923",
      night: "#142c39",
      ash: "#64747a",
      paper: "#ceb88b",
      gold: "#d8ad63",
      red: "#8f312c",
      light: "#f5dc9e",
    };
  let g = ctx,
    backgrounds = {},
    grain,
    dust,
    total = DATA.duration,
    stage,
    stageCtx;
  const profile = DATA.style || {
    id: "025",
    theme: "woodblock",
    accent: "#ead4a0",
    effect: "woodblock",
  };
  const cl = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x)),
    e = (x) => x * x * (3 - 2 * x);
  function rng(seed) {
    let v = seed >>> 0;
    return () => {
      v = (1664525 * v + 1013904223) >>> 0;
      return v / 4294967296;
    };
  }
  function poly(ps, fill, stroke = null, w = 1) {
    g.beginPath();
    ps.forEach((p, i) => (i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])));
    g.closePath();
    if (fill) {
      g.fillStyle = fill;
      g.fill();
    }
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = w;
      g.stroke();
    }
  }
  function path(pts, col, w = 1) {
    g.beginPath();
    pts.forEach((p, i) => (i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])));
    g.strokeStyle = col;
    g.lineWidth = w;
    g.lineJoin = "round";
    g.lineCap = "round";
    g.stroke();
  }
  function oval(x, y, r1, r2, fill, stroke = null, w = 1) {
    g.beginPath();
    g.ellipse(x, y, r1, r2, 0, 0, 2 * Math.PI);
    if (fill) {
      g.fillStyle = fill;
      g.fill();
    }
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = w;
      g.stroke();
    }
  }
  function rect(x, y, w, h, fill, stroke = null, width = 1) {
    g.fillStyle = fill;
    g.fillRect(x, y, w, h);
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = width;
      g.strokeRect(x, y, w, h);
    }
  }
  function curve(p, stroke, width = 2, fill = null) {
    g.beginPath();
    g.moveTo(p[0], p[1]);
    for (let i = 2; i < p.length; i += 6) g.bezierCurveTo(...p.slice(i, i + 6));
    if (fill) {
      g.fillStyle = fill;
      g.fill();
    }
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = width;
      g.stroke();
    }
  }
  function glow(x, y, r, color, alpha = 1) {
    const a = g.createRadialGradient(x, y, 0, x, y, r);
    a.addColorStop(0, color);
    a.addColorStop(1, "rgba(0,0,0,0)");
    g.save();
    g.globalCompositeOperation = "screen";
    g.globalAlpha = alpha;
    g.fillStyle = a;
    g.fillRect(x - r, y - r, r * 2, r * 2);
    g.restore();
  }
  function grad(x0, y0, x1, y1, a, b) {
    let v = g.createLinearGradient(x0, y0, x1, y1);
    v.addColorStop(0, a);
    v.addColorStop(1, b);
    return v;
  }
  function hatchPoly(ps, seed, col = "#91a19b", alpha = 0.16, pitch = 7) {
    g.save();
    g.beginPath();
    ps.forEach((p, i) => (i ? g.lineTo(...p) : g.moveTo(...p)));
    g.closePath();
    g.clip();
    g.globalAlpha = alpha;
    let r = rng(seed);
    for (let x = -900; x < 1500; x += pitch) {
      let shift = r() * 7;
      path(
        [
          [x + shift, -30],
          [x + 900 + shift, 1000],
        ],
        col,
        0.7 + r() * 0.7,
      );
    }
    g.restore();
  }
  function leaf(x, y, s, rot, col) {
    g.save();
    g.translate(x, y);
    g.rotate(rot);
    curve(
      [
        0,
        0,
        s * 0.5,
        -s * 0.7,
        s * 0.86,
        -s * 0.22,
        s,
        0,
        s * 0.65,
        s * 0.15,
        s * 0.25,
        s * 0.32,
        0,
        0,
      ],
      null,
      0,
      col,
    );
    g.restore();
  }
  function roof(x, y, w, h, seed = 1) {
    const r = rng(seed);
    const ps = [
      [x - w * 0.55, y + h],
      [x - w * 0.4, y + h * 0.6],
      [x - w * 0.22, y + h * 0.24],
      [x, y],
      [x + w * 0.28, y + h * 0.28],
      [x + w * 0.57, y + h * 0.87],
      [x + w * 0.5, y + h],
    ];
    poly(ps, "#1c2a2a", "#0c161b", 3);
    g.save();
    g.beginPath();
    ps.forEach((p, i) => (i ? g.lineTo(...p) : g.moveTo(...p)));
    g.closePath();
    g.clip();
    for (let i = 0; i < 70; i++) {
      let p = r();
      path(
        [
          [x - w * 0.58 + p * w * 1.2, y + h * 1.05],
          [x + (p - 0.5) * w * 0.33, y - h * 0.03],
        ],
        "#667067",
        0.7 + r() * 0.8,
      );
    }
    for (let i = 1; i <= 6; i++)
      path(
        [
          [x - w * 0.7, y + (h * i) / 6],
          [x + w * 0.7, y + (h * i) / 6],
        ],
        "#101b20",
        2,
      );
    g.restore();
    path(
      [
        [x - w * 0.57, y + h],
        [x + w * 0.57, y + h],
      ],
      "#899084",
      2,
    );
  }
  function bamboo(x, y, s, seed, fg = false) {
    const r = rng(seed);
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    for (let j = 0; j < 5; j++) {
      let b = (j - 2) * 15,
        tilt = (r() - 0.5) * 55;
      path(
        [
          [b, 0],
          [b + tilt * 0.35, -140],
          [b + tilt, -305],
        ],
        fg ? "#0b1c24" : "#344953",
        3 + j * 0.5,
      );
      for (let i = 0; i < 6; i++) {
        let yy = -40 - i * 42,
          xx = b + tilt * (-yy / 305);
        path(
          [
            [xx - 4, yy],
            [xx + 3, yy],
          ],
          fg ? "#2a4446" : "#78918a",
          1.7,
        );
        let dx = (j % 2 ? 1 : -1) * (22 + r() * 38);
        path(
          [
            [xx, yy],
            [xx + dx, yy - 22],
          ],
          "#263d41",
          1.5,
        );
        for (let l = 0; l < 4; l++)
          leaf(
            xx + (dx * l) / 4,
            yy - (22 * l) / 4,
            18 + r() * 13,
            -1.2 + (j % 2 ? 1 : -1) * r(),
            fg ? "#10252c" : "#476267",
          );
      }
    }
    g.restore();
  }
  function village() {
    let sky = grad(0, 0, 0, H, "#0a1829", "#3b5253");
    g.fillStyle = sky;
    g.fillRect(0, 0, W, H);
    glow(388, 210, 160, "rgba(177,204,195,.20)");
    oval(386, 210, 64, 64, "#acc5bd", "#d0d9c3", 1.2);
    g.globalAlpha = 0.21;
    oval(355, 211, 29, 49, "#657f7d");
    g.globalAlpha = 1;
    let r = rng(7);
    for (let j = 0; j < 4; j++) {
      let ps = [[-50, H]];
      for (let x = -50; x <= 590; x += 10)
        ps.push([
          x,
          365 +
            j * 100 +
            40 * Math.sin(x * 0.016 + j * 1.8) +
            20 * Math.cos(x * 0.029 + j),
        ]);
      ps.push([590, H]);
      poly(ps, ["#3a565d", "#2c4650", "#1b3440", "#142a30"][j]);
    }
    for (let j = 0; j < 70; j++) {
      let x = r() * W,
        y = 488 + r() * 128;
      path(
        [
          [x, y],
          [x + 10 + r() * 60, y - 3 + r() * 5],
        ],
        "rgba(142,172,164,.12)",
        1,
      );
    }
    let houseX = 270,
      houseY = 590;
    rect(122, houseY, 294, 177, "#604d33", "#14232b", 3);
    roof(houseX, 440, 340, 170, 10);
    for (let i = 0; i < 18; i++) {
      let x = 126 + i * 16.2;
      path(
        [
          [x, 597],
          [x, 764],
        ],
        i % 3 ? "#2f3936" : "#9e8260",
        1.3,
      );
    }
    rect(239, 632, 67, 137, "#192529", "#a88b58", 2);
    rect(332, 629, 48, 51, "#c9944d", "#332b29", 3);
    path(
      [
        [356, 628],
        [356, 680],
      ],
      "#50412d",
      2,
    );
    path(
      [
        [333, 655],
        [379, 655],
      ],
      "#50412d",
      2,
    );
    for (let x of [147, 395]) {
      poly(
        [
          [x, 767],
          [x + 16, 767],
          [x + 11, 844],
          [x - 5, 844],
        ],
        "#2b3330",
      );
    }
    for (let i = 0; i < 7; i++)
      path(
        [
          [222 + i * 13, 786 + i * 10],
          [321 - i * 5, 786 + i * 10],
        ],
        "#988361",
        2,
      );
    bamboo(40, 852, 1.5, 31, true);
    bamboo(509, 861, 1.65, 21, true);
    for (let j = 0; j < 140; j++) {
      let x = r() * W,
        y = 812 + r() * H * 0.18;
      path(
        [
          [x, y],
          [x + (r() - 0.5) * 22, y - 5 - r() * 16],
        ],
        "#253b3d",
        1,
      );
    }
  }
  function room(style = "room") {
    const r = rng(style === "dawn" ? 45 : 16);
    g.fillStyle = grad(
      0,
      0,
      0,
      H,
      style === "dawn" ? "#677c7a" : "#192d39",
      style === "dawn" ? "#344943" : "#1c2425",
    );
    g.fillRect(0, 0, W, H);
    // Layered house: open beams, bamboo lattices, aged plank walls and floorboards.
    poly(
      [
        [0, 75],
        [345, 115],
        [345, 656],
        [0, 795],
      ],
      "#5a574a",
      "#162429",
      3,
    );
    poly(
      [
        [345, 115],
        [540, 0],
        [540, 790],
        [345, 656],
      ],
      "#293b3d",
      "#101d23",
      3,
    );
    hatchPoly(
      [
        [0, 75],
        [345, 115],
        [345, 656],
        [0, 795],
      ],
      21,
      "#1b3036",
      0.28,
      6,
    );
    hatchPoly(
      [
        [345, 115],
        [540, 0],
        [540, 790],
        [345, 656],
      ],
      31,
      "#819d96",
      0.13,
      6,
    );
    for (let y = 145; y < 790; y += 57) {
      path(
        [
          [0, y + 35],
          [342, y - 7],
        ],
        "#222c2e",
        2,
      );
      path(
        [
          [0, y + 39],
          [340, y - 2],
        ],
        "rgba(182,164,119,.28)",
        1,
      );
    }
    for (let x = 362; x < 540; x += 29) {
      path(
        [
          [x, 90 - (x - 362) * 0.36],
          [x, 690 + (x - 345) * 0.51],
        ],
        "#18292e",
        3,
      );
      path(
        [
          [x + 3, 90 - (x - 362) * 0.36],
          [x + 3, 690 + (x - 345) * 0.51],
        ],
        "rgba(126,144,130,.21)",
        1,
      );
    }
    poly(
      [
        [0, 795],
        [345, 656],
        [540, 790],
        [540, H],
        [0, H],
      ],
      "#323837",
    );
    for (let x = -510; x < 1100; x += 65)
      path(
        [
          [345, 656],
          [x, 960],
        ],
        "#18272b",
        2.2,
      );
    for (let y = 785; y < H; y += 43)
      path(
        [
          [0, y],
          [540, y],
        ],
        "rgba(121,121,95,.28)",
        1.5,
      );
    poly(
      [
        [0, 0],
        [540, 0],
        [540, 70],
        [345, 126],
        [0, 90],
      ],
      "#14222a",
    );
    path(
      [
        [0, 90],
        [345, 126],
        [540, 70],
      ],
      "#85998a",
      2,
    );
    // Crossbar & window, moonlight across the floor.
    rect(42, 248, 146, 189, "#112938", "#8a7754", 4);
    g.save();
    g.beginPath();
    g.rect(47, 253, 136, 178);
    g.clip();
    rect(47, 253, 136, 178, grad(0, 253, 0, 431, "#435e74", "#142f40"));
    oval(137, 299, 27, 27, "#bed7c4");
    for (let i = 0; i < 7; i++)
      path(
        [
          [47 + i * 20, 253],
          [47 + i * 20, 430],
        ],
        "#1a353e",
        2,
      );
    g.restore();
    path(
      [
        [115, 248],
        [115, 436],
      ],
      "#8a7754",
      4,
    );
    path(
      [
        [43, 342],
        [188, 342],
      ],
      "#8a7754",
      4,
    );
    poly(
      [
        [49, 437],
        [183, 437],
        [318, 840],
        [90, 902],
      ],
      "rgba(163,194,190,.11)",
    );
    // Damp wall, knots and rich etched texture.
    for (let j = 0; j < 155; j++) {
      const x = r() * W,
        y = 110 + r() * 570;
      path(
        [
          [x, y],
          [x + 4 + r() * 14, y - 1],
        ],
        "rgba(12,22,27,.20)",
        1.3,
      );
    }
  }
  function makeBG(key, fn) {
    const c = document.createElement("canvas");
    c.width = 1080;
    c.height = 1920;
    const old = g;
    g = c.getContext("2d", { alpha: false });
    g.scale(2, 2);
    fn();
    g = old;
    backgrounds[key] = c;
  }
  function furniture(x, y, w = 280) {
    poly(
      [
        [x, y],
        [x + w, y - 20],
        [x + w + 30, y + 32],
        [x - 18, y + 54],
      ],
      "#917345",
      "#172726",
      2,
    );
    poly(
      [
        [x - 18, y + 54],
        [x + w + 30, y + 32],
        [x + w + 24, y + 56],
        [x - 14, y + 76],
      ],
      "#493d30",
      "#182328",
      2,
    );
    poly(
      [
        [x + 3, y + 72],
        [x + 24, y + 69],
        [x + 14, y + 210],
        [x - 7, y + 221],
      ],
      "#423c30",
      "#1c2c2e",
      2,
    );
    poly(
      [
        [x + w - 26, y + 55],
        [x + w - 6, y + 52],
        [x + w - 11, y + 181],
        [x + w - 32, y + 188],
      ],
      "#41392b",
      "#1c2c2e",
      2,
    );
    for (let i = 0; i < 14; i++)
      path(
        [
          [x + 3, y + i * 3],
          [x + w - 7, y + i * 3 - 17],
        ],
        "rgba(41,46,35,.35)",
        1,
      );
  }
  function lamp(x, y, s, t, light = 1) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    oval(0, 3, 32, 8, "#4a3829", "#a18b5b", 1.2);
    poly(
      [
        [-16, 0],
        [-21, -36],
        [-9, -47],
        [10, -47],
        [20, -36],
        [15, 0],
      ],
      "#905f38",
      "#211f1a",
      2,
    );
    rect(-5, -56, 10, 10, "#c2a16d", "#3c3528", 1);
    let flick = 1 + 0.13 * Math.sin(t * 17) + 0.06 * Math.sin(t * 33 + 1);
    let h = 33 * flick;
    glow(
      0,
      -58,
      155,
      "rgba(252,151,62,.45)",
      light * (0.76 + 0.2 * Math.sin(t * 13) ** 2),
    );
    curve(
      [0, -55, -15, -69, -7, -82, 2, -58, 19, -76, 12, -47, 0, -55],
      null,
      0,
      "#f3ac4b",
    );
    oval(1, -60, 4, h * 0.35, "#fff2b9");
    g.restore();
  }
  function key(x, y, s, t) {
    g.save();
    g.translate(x, y);
    g.rotate(0.22);
    g.scale(s, s);
    oval(0, 0, 25, 22, null, "#dbbd72", 6);
    oval(0, 0, 25, 22, null, "#785737", 1.8);
    path(
      [
        [16, 12],
        [66, 65],
        [74, 56],
      ],
      "#dbbd72",
      9,
    );
    path(
      [
        [54, 53],
        [66, 39],
      ],
      "#dbbd72",
      7,
    );
    path(
      [
        [21, 16],
        [66, 65],
      ],
      "#fff0aa",
      1.6,
    );
    g.restore();
  }
  function jar(x, y, s, p, crack = false) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    oval(0, 8, 53, 14, "rgba(4,12,15,.55)");
    curve(
      [
        -24, -100, -51, -72, -53, -34, -44, -6, -19, 15, 20, 14, 43, -4, 61,
        -42, 51, -82, 23, -100,
      ],
      "#1a2525",
      2.5,
      grad(-50, -40, 50, -40, "#513a29", "#ae7851"),
    );
    g.beginPath();
    g.ellipse(0, -100, 26, 8, 0, 0, Math.PI * 2);
    g.fillStyle = "#302d25";
    g.fill();
    g.strokeStyle = "#b79562";
    g.lineWidth = 2;
    g.stroke();
    for (let i = 0; i < 5; i++)
      curve(
        [
          -41,
          -20 - i * 12,
          -20,
          -6 - i * 12,
          21,
          -8 - i * 12,
          44,
          -25 - i * 12,
        ],
        "rgba(42,33,26,.60)",
        1.7,
      );
    poly(
      [
        [-28, -106],
        [29, -106],
        [44, -76],
        [22, -82],
        [8, -64],
        [-6, -85],
        [-39, -72],
      ],
      "#8e332f",
      "#3d2728",
      2,
    );
    path(
      [
        [-33, -88],
        [35, -91],
      ],
      "#b79657",
      3,
    );
    path(
      [
        [-19, -103],
        [-23, -77],
      ],
      "#d57d58",
      1.4,
    );
    if (crack || p > 0.85) {
      path(
        [
          [11, -99],
          [-9, -77],
          [6, -65],
          [-18, -40],
          [1, -22],
          [-5, 2],
        ],
        "#171819",
        3.7,
      );
      path(
        [
          [11, -99],
          [-9, -77],
          [6, -65],
          [-18, -40],
          [1, -22],
          [-5, 2],
        ],
        "#e4b17d",
        0.8,
      );
    }
    g.restore();
  }
  function bowl(x, y, s, meat = false) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    oval(0, 5, 47, 14, "rgba(0,0,0,.35)");
    poly(
      [
        [-46, -10],
        [-29, 21],
        [29, 21],
        [46, -10],
      ],
      "#c7b483",
      "#293338",
      2,
    );
    oval(0, -10, 46, 10, meat ? "#853f3c" : "#e1d6b4", "#65563c", 2);
    for (let i = 0; i < 5; i++)
      oval(
        -26 + i * 12,
        -11 + (i % 2) * 3,
        4 + (i % 2),
        2,
        meat ? "#c07a66" : "#f1e9cf",
      );
    g.restore();
  }
  function incense(x, y, t) {
    bowl(x, y, 1.1);
    for (let j = -1; j <= 1; j++) {
      path(
        [
          [x + j * 11, y - 14],
          [x + j * 16, y - 76],
        ],
        "#b06f45",
        2.7,
      );
      glow(x + j * 16, y - 77, 10, "rgba(250,114,54,.6)");
      oval(x + j * 16, y - 77, 2, 2, "#ffe5a1");
      for (let i = 0; i < 5; i++) {
        let p = (t * 0.2 + i * 0.19) % 1;
        let xx = x + j * 16 + Math.sin(t * 0.4 + p * 8 + j) * 12 * p,
          yy = y - 79 - p * 100;
        g.globalAlpha = (1 - p) * 0.32;
        oval(xx, yy, 4 + p * 13, 9 + p * 27, "#96a6a2");
        g.globalAlpha = 1;
      }
    }
  }
  function person(x, y, s, t, kind = "woman", move = 0, acting = true) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    oval(0, 7, 55, 13, "rgba(7,16,22,.46)");
    const walk = acting ? Math.sin(t * 4.2) * 11 * move : 0,
      breathe = Math.sin(t * 2) * 2;
    // Folded cloth, articulated arms/feet, different silhouettes and clothing.
    let coat =
      kind === "woman"
        ? "#843c35"
        : kind === "sorcerer"
          ? "#53524d"
          : "#556e68";
    path(
      [
        [-15, -82],
        [-24 + walk, -15],
        [-26 + walk, 0],
      ],
      "#171f23",
      17,
    );
    path(
      [
        [15, -82],
        [24 - walk, -15],
        [26 - walk, 0],
      ],
      "#19252a",
      17,
    );
    poly(
      [
        [-24, -158],
        [15, -158],
        [38, -90],
        [49, -68],
        [-41, -68],
        [-32, -104],
      ],
      coat,
      "#0c1c24",
      2.4,
    );
    for (let i = 0; i < 7; i++)
      curve(
        [
          -20 + i * 6,
          -145,
          -17 + i * 5,
          -128,
          -24 + i * 7,
          -97,
          -27 + i * 8,
          -73,
        ],
        "rgba(215,177,123,.27)",
        1.2,
      );
    path(
      [
        [-22, -149],
        [-54 + walk, -112],
        [-41 + walk, -86],
      ],
      "#16252c",
      14,
    );
    path(
      [
        [18, -151],
        [45 - walk, -116],
        [56 - walk, -127 + breathe],
      ],
      "#15252d",
      14,
    );
    path(
      [
        [-21, -146],
        [-51 + walk, -114],
        [-40 + walk, -88],
      ],
      coat,
      9,
    );
    path(
      [
        [19, -148],
        [43 - walk, -116],
        [55 - walk, -128 + breathe],
      ],
      coat,
      9,
    );
    oval(-40 + walk, -86, 6, 8, "#bba47d");
    oval(55 - walk, -128 + breathe, 6, 7, "#bba47d");
    g.save();
    g.translate(0, -180 + breathe * 0.28);
    // Carved head, face is deliberately original and minimally featured.
    oval(0, 0, 24, 29, "#aa9679", "#212c2e", 2.1);
    poly(
      [
        [-23, -1],
        [-24, -30],
        [5, -32],
        [23, -18],
        [18, -5],
        [-4, -16],
      ],
      "#172429",
    );
    if (kind === "woman") {
      curve(
        [-25, -20, -39, 1, -30, 19, -37, 36, -11, 30, -9, 11, -17, -7],
        null,
        0,
        "#172429",
      );
      oval(-23, -30, 12, 11, "#14242c");
    }
    if (kind === "sorcerer") {
      poly(
        [
          [-47, -21],
          [-3, -45],
          [39, -22],
          [21, -17],
          [-26, -16],
        ],
        "#17242a",
        "#9e9271",
        1.6,
      );
      path(
        [
          [-42, -22],
          [33, -23],
        ],
        "#a69670",
        1.2,
      );
    }
    path(
      [
        [-13, 5],
        [-3, 7],
      ],
      "#24353a",
      2,
    );
    path(
      [
        [7, 5],
        [14, 4],
      ],
      "#24353a",
      2,
    );
    path(
      [
        [2, 8],
        [1, 16],
        [5, 17],
      ],
      "#756853",
      1,
    );
    g.restore();
    path(
      [
        [-20, -157],
        [0, -138],
        [16, -156],
      ],
      "#cfbd92",
      2,
    );
    g.restore();
  }
  function spirit(x, y, s, t, pose = "upright", p = 0) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    g.globalAlpha = cl((p + 0.2) * 2);
    oval(0, 7, 70, 14, "rgba(6,13,23,.5)");
    let crawl = pose === "crawl" || pose === "count",
      bob = Math.sin(t * 4) * 5;
    if (crawl) {
      path(
        [
          [-17, -61],
          [-78, -45 + bob],
          [-114, -4],
        ],
        "#172228",
        21,
      );
      path(
        [
          [15, -58],
          [71, -34 - bob],
          [104, 2],
        ],
        "#18252a",
        18,
      );
      path(
        [
          [-55, -45],
          [-97, -8],
        ],
        "#657473",
        1.5,
      );
      path(
        [
          [38, -46],
          [83, -24],
        ],
        "#657473",
        1.4,
      );
      poly(
        [
          [-48, -77],
          [-10, -106],
          [48, -75],
          [19, -30],
          [-29, -36],
        ],
        "#233339",
        "#0b1a22",
        3,
      );
    } else {
      poly(
        [
          [-31, -151],
          [27, -153],
          [47, -69],
          [15, -49],
          [-43, -70],
        ],
        "#23363a",
        "#0c1c22",
        2,
      );
      path(
        [
          [-21, -58],
          [-54, -31],
          [-34, 3],
        ],
        "#18292e",
        17,
      );
      path(
        [
          [18, -58],
          [53, -30],
          [37, 3],
        ],
        "#16282e",
        17,
      );
      path(
        [
          [-26, -139],
          [-69, -87 + bob],
          [-84, -48],
        ],
        "#16272e",
        14,
      );
      path(
        [
          [21, -138],
          [62, -100 - bob],
          [86, -57],
        ],
        "#152830",
        14,
      );
    }
    for (let i = 0; i < 6; i++)
      path(
        [
          [-20 + i * 8, crawl ? -80 : -140],
          [-27 + i * 9, crawl ? -42 : -67],
        ],
        "#536b68",
        1,
      );
    g.save();
    g.translate(crawl ? -12 : 0, crawl ? -104 : -171);
    let turn = pose === "count" ? Math.PI * e(cl((p - 0.2) / 0.35)) : 0;
    // Uneven head outline and distinct pupil-less pale eye slits; rotation is chained to the speaking beat.
    g.rotate(turn * 0.17);
    poly(
      [
        [-40, -30],
        [-26, -48],
        [0, -54],
        [31, -40],
        [43, -15],
        [34, 23],
        [10, 40],
        [-23, 28],
        [-42, 8],
      ],
      "#28393f",
      "#101c26",
      3,
    );
    g.globalAlpha *= 0.82;
    hatchPoly(
      [
        [-40, -30],
        [-26, -48],
        [0, -54],
        [31, -40],
        [43, -15],
        [34, 23],
        [10, 40],
        [-23, 28],
        [-42, 8],
      ],
      41,
      "#95aca4",
      0.2,
      5,
    );
    g.globalAlpha = 1;
    if (pose !== "crawl" || p > 0.55) {
      let blink = Math.max(
        0.12,
        1 - Math.pow(Math.max(0, Math.cos(t * 1.6 + 0.4)), 42),
      );
      glow(-17, -8, 18, "rgba(198,225,198,.18)");
      glow(17, -8, 18, "rgba(198,225,198,.18)");
      poly(
        [
          [-29, -10],
          [-5, -7],
          [-9, -7 + 7 * blink],
          [-28, -7 + 6 * blink],
        ],
        "#d9e5cb",
      );
      poly(
        [
          [5, -7],
          [29, -10],
          [27, -7 + 6 * blink],
          [8, -7 + 7 * blink],
        ],
        "#d9e5cb",
      );
    }
    path(
      [
        [-16, 19],
        [-3, 22],
        [12, 18],
      ],
      "#9b8c71",
      1.2,
    );
    g.restore();
    g.restore();
  }
  function book(x, y, s) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    poly(
      [
        [-92, -44],
        [-2, -32],
        [-2, 44],
        [-91, 31],
      ],
      "#b7a47e",
      "#3a443e",
      2,
    );
    poly(
      [
        [2, -32],
        [92, -44],
        [91, 31],
        [2, 44],
      ],
      "#c1ab81",
      "#3a443e",
      2,
    );
    for (let j = 0; j < 8; j++) {
      path(
        [
          [-83, -32 + j * 8],
          [-12, -23 + j * 8],
        ],
        "#84765b",
        1,
      );
      path(
        [
          [12, -23 + j * 8],
          [82, -32 + j * 8],
        ],
        "#84765b",
        1,
      );
    }
    g.restore();
  }
  function chest(x, y, s, p) {
    g.save();
    g.translate(x, y);
    g.scale(s, s);
    oval(0, 14, 97, 21, "rgba(9,13,18,.6)");
    poly(
      [
        [-100, -67],
        [99, -67],
        [99, 8],
        [-100, 8],
      ],
      "#785332",
      "#182628",
      2.7,
    );
    let h = 29 + 18 * Math.sin(Math.PI * p);
    poly(
      [
        [-100, -67],
        [98, -67],
        [77, -67 - h],
        [-78, -67 - h],
      ],
      "#9b7543",
      "#213330",
      2.6,
    );
    for (let i = 0; i < 5; i++)
      path(
        [
          [-94, -58 + i * 13],
          [94, -58 + i * 13],
        ],
        "#483b2d",
        1.5,
      );
    rect(-17, -56, 34, 39, "#b6a16a", "#43332b", 2);
    oval(0, -38, 4, 4, "#27312d");
    for (let a of [-74, 76])
      path(
        [
          [a, -65],
          [a, 5],
        ],
        "#c1a466",
        4,
      );
    g.restore();
  }
  function clock(x, y, t) {
    g.save();
    g.translate(x, y);
    oval(0, 0, 66, 66, "#443b2d", "#b79f68", 3);
    oval(0, 0, 54, 54, "#d6c6a2", "#574c39", 2);
    for (let i = 0; i < 12; i++) {
      let a = (i * Math.PI) / 6;
      path(
        [
          [Math.sin(a) * 44, -Math.cos(a) * 44],
          [Math.sin(a) * 50, -Math.cos(a) * 50],
        ],
        "#3a3b35",
        2,
      );
    }
    path(
      [
        [0, 0],
        [0, -37],
      ],
      "#262e2f",
      3,
    );
    let a = (t * Math.PI * 2) / 60;
    path(
      [
        [0, 0],
        [Math.sin(a) * 47, -Math.cos(a) * 47],
      ],
      "#8e322b",
      1.5,
    );
    oval(0, 0, 3, 3, "#423d31");
    g.restore();
  }
  function bed(x, y) {
    poly(
      [
        [x, y],
        [x + 243, y - 23],
        [x + 266, y + 46],
        [x - 10, y + 68],
      ],
      "#9d9677",
      "#233136",
      3,
    );
    poly(
      [
        [x - 10, y + 68],
        [x + 266, y + 46],
        [x + 256, y + 94],
        [x - 4, y + 115],
      ],
      "#71664e",
      "#253434",
      2,
    );
    poly(
      [
        [x + 12, y + 17],
        [x + 214, y - 3],
        [x + 244, y + 43],
        [x + 1, y + 61],
      ],
      "#63756d",
      "#2f4242",
      2,
    );
    for (let i = 0; i < 9; i++) {
      path(
        [
          [x + 12 + i * 21, y + 18],
          [x + i * 24, y + 61],
        ],
        "#8a9989",
        1,
      );
    }
    poly(
      [
        [x + 7, y + 110],
        [x + 24, y + 107],
        [x + 20, y + 163],
        [x + 5, y + 166],
      ],
      "#36403a",
    );
    poly(
      [
        [x + 228, y + 96],
        [x + 245, y + 93],
        [x + 239, y + 149],
        [x + 224, y + 152],
      ],
      "#343c37",
    );
  }
  function particles(t, k) {
    g.save();
    for (let a of dust) {
      let x = (a.x + 18 * Math.sin(t * 0.27 + a.p) + W) % W,
        y = (a.y - t * a.speed + H * 10) % H;
      g.globalAlpha = a.a * (0.55 + 0.45 * Math.sin(t * 0.9 + a.p) ** 2);
      oval(x, y, a.s, a.s * 0.72, k === "village" ? "#cbd4b7" : "#efc98b");
    }
    g.restore();
  }
  function drawScene(s, t, m, p) {
    let k = s.kind,
      l = t - s.start,
      flick = (0.75 + 0.25 * Math.sin(l * 8) ** 2) * (m[7] || 1);
    const words = s.caption.toLowerCase();
    if (k === "bed" && /bóng người|bò ra/.test(words)) k = "creature";
    if (k === "bed" && /nhìn ngược|hai con mắt|chỉ đợi bạn/.test(words))
      k = "eyes";
    if (k === "jar" && /nứt|sáng hôm/.test(words)) k = "dawn";
    if (k === "offering" && /ác mộng|tai họa|lòng tham/.test(words)) k = "jar";
    let bg = k === "village" ? "village" : k === "dawn" ? "dawn" : "room";
    g.save();
    g.translate(W / 2 + (m[0] || 0), H / 2 + (m[1] || 0));
    g.scale(m[2] || 1, m[2] || 1);
    g.translate(-W / 2, -H / 2);
    g.drawImage(backgrounds[bg], 0, 0, W, H);
    if (k === "village") {
      glow(355, 652, 170, "rgba(224,148,63,.3)", flick);
      person(258 + (m[3] || 0), 835, 1.15, l, "person", 1);
      bamboo(13, 910, 0.9, 71, true);
    } else if (k === "key") {
      furniture(96, 590, 328);
      lamp(398, 590, 0.9, l, flick);
      if (p < 0.75) {
        g.save();
        g.globalAlpha = 1 - e(cl((p - 0.5) / 0.25));
        g.translate(205 + (m[3] || 0), 620 + (m[4] || 0));
        g.rotate(m[5] || 0);
        key(0, 0, 1.27, l);
        g.restore();
      }
      // Hand reaching across, then empty tabletop; silhouette withdraws.
      g.save();
      g.translate(55 - e(p) * 70, 607);
      g.rotate(-0.2);
      poly(
        [
          [-95, -35],
          [22, -16],
          [110, -4],
          [132, 14],
          [115, 25],
          [30, 8],
          [-95, 37],
        ],
        "#a39778",
        "#24312e",
        2,
      );
      path(
        [
          [30, -9],
          [106, 9],
        ],
        "#6b604e",
        2,
      );
      g.restore();
    } else if (k === "incense") {
      furniture(116, 604, 295);
      lamp(372, 589, 0.79, l, flick);
      incense(242, 623, l);
      spirit(457, 668, 0.65, l, "upright", p * 0.5);
    } else if (k === "stairs") {
      for (let j = 0; j < 9; j++) {
        let x = 40 + j * 39,
          y = 402 + j * 37;
        poly(
          [
            [x, y],
            [x + 107, y - 14],
            [x + 116, y + 8],
            [x + 5, y + 24],
          ],
          "#827052",
          "#192e32",
          2,
        );
        path(
          [
            [x, y + 2],
            [x + 103, y - 12],
          ],
          "#b0a37d",
          1,
        );
      }
      spirit(433, 753, 1.05, l, "upright", p);
      glow(400, 700, 115, "rgba(98,153,150,.14)");
    } else if (k === "sorcerer") {
      furniture(82, 601, 354);
      jar(310, 600, 1.18, p);
      lamp(126, 593, 0.85, l, flick);
      book(235, 623, 0.82);
      person(412 + (m[3] || 0), 748, 1.26, l, "sorcerer", 0.5);
      g.save();
      g.translate(294, 524);
      g.rotate(l * 0.09);
      for (let j = 0; j < 9; j++) {
        g.rotate((2 * Math.PI) / 9);
        path(
          [
            [0, -46],
            [0, -84],
            [7, -96],
          ],
          "rgba(170,57,47,.46)",
          1.8,
        );
      }
      g.restore();
    } else if (k === "jar" || k === "dawn") {
      furniture(91, 631, 330);
      lamp(143, 621, 0.9, l, flick);
      g.save();
      g.translate(304 + (m[3] || 0), 625 + (m[4] || 0));
      g.rotate(m[5] || 0);
      jar(0, 0, 2.0, p, k === "dawn");
      g.restore();
      if (k === "jar") {
        for (let i = 0; i < 5; i++) {
          let a = t * 0.4 + i * 1.2;
          curve(
            [
              322,
              518,
              322 + 70 * Math.cos(a),
              454,
              324 + 85 * Math.sin(a),
              459,
              324 + 100 * Math.sin(a),
              400,
            ],
            "rgba(173,151,101,.25)",
            1.2,
          );
        }
      } else {
        g.save();
        g.translate(100, 813);
        g.rotate(-1.22);
        person(0, 0, 0.8, 0, "woman", 0, false);
        g.restore();
      }
    } else if (k === "door") {
      rect(252, 276, 166, 445, "#17282e", "#928166", 5);
      rect(267, 292, 73, 418, "#263b3c", "#526c66", 2);
      path(
        [
          [345, 289],
          [345, 710],
        ],
        "#6e705a",
        3,
      );
      g.save();
      g.translate(257 + e(p) * 140, 753);
      spirit(0, 0, 0.86, l, "crawl", p);
      g.restore();
      glow(406, 668, 160, "rgba(146,185,177,.18)");
    } else if (k === "chest") {
      chest(276, 690, 1.48, p);
      lamp(130, 703, 0.6, l, flick);
      spirit(430, 750, 0.78, l, "upright", p);
    } else if (k === "clock") {
      clock(285, 423, l);
      furniture(118, 660, 272);
      lamp(390, 650, 0.7, l, flick);
      person(158 + (m[3] || 0), 804, 1.08, l, "woman", 1);
    } else if (k === "offering") {
      bowl(246, 720, 1.45);
      bowl(371, 705, 1.27, true);
      jar(442, 658, 0.72, p);
      lamp(104, 727, 0.9, l, flick);
      spirit(432, 721, 0.7, l, "crawl", p * 0.7);
    } else if (k === "woman") {
      person(207 + (m[3] || 0), 785 + (m[4] || 0), 1.68, l, "woman", 1);
      lamp(309 + (m[3] || 0), 568, 1.01, l, flick);
      spirit(444, 731, 0.72, l, "crawl", p * 0.88);
    } else if (k === "creature" || k === "count") {
      bowl(185, 731, 0.99, true);
      lamp(k === "count" ? 100 : 110, 739, 0.75, l, flick);
      g.save();
      g.translate(321 + (m[3] || 0), 735 + (m[4] || 0));
      g.rotate(m[5] || 0);
      g.scale(m[6] || 1, m[6] || 1);
      spirit(
        0,
        0,
        k === "count" ? 2.0 : 1.63,
        l,
        k === "count" ? "count" : "crawl",
        p,
      );
      g.restore();
      if (k === "count") glow(315, 487, 160, "rgba(120,180,171,.09)");
    } else if (k === "bed" || k === "eyes") {
      bed(53, 580);
      lamp(435, 617, 0.7, l, flick);
      if (k === "eyes") {
        g.save();
        g.globalAlpha = e(cl((p - 0.12) * 1.9));
        oval(430, 668, 44, 25, "#071821");
        glow(430, 659, 58, "rgba(144,193,175,.21)");
        poly(
          [
            [405, 655],
            [423, 657],
            [420, 664],
            [405, 663],
          ],
          "#e1ebce",
        );
        poly(
          [
            [437, 657],
            [455, 655],
            [454, 663],
            [439, 664],
          ],
          "#e1ebce",
        );
        g.restore();
      }
    } else {
      furniture(116, 604, 295);
      book(242, 632, 1.2);
      lamp(396, 604, 0.86, l, flick);
      person(174, 812, 1.1, l, "person", 0.6);
    }
    particles(t, k);
    g.restore();
  }
  function styleEffect(t, s, p) {
    const effect = profile.effect;
    g.save();
    if (effect === "rain" || effect === "mist" || effect === "wind") {
      let r = rng(s.seed + 77);
      g.strokeStyle =
        effect === "rain" ? "rgba(172,221,228,.28)" : "rgba(195,220,192,.19)";
      g.lineWidth = 0.7;
      for (let i = 0; i < (effect === "rain" ? 58 : 17); i++) {
        let x = (r() * W + t * (effect === "rain" ? -57 : 13) + W * 100) % W,
          y = (r() * H + t * (effect === "rain" ? 160 : 7) + H * 100) % H;
        path(
          [
            [x, y],
            [
              x + (effect === "rain" ? -13 : 26),
              y + (effect === "rain" ? 42 : 5),
            ],
          ],
          g.strokeStyle,
          0.65,
        );
      }
    }
    if (effect === "vhs") {
      g.globalAlpha = 0.15;
      for (let y = 0; y < H; y += 5) rect(0, y, W, 1, "#09131c");
      g.globalAlpha = 0.07 + 0.06 * Math.sin(t * 17) ** 2;
      rect(0, (t * 68) % H, W, 9, "#b9efce");
      g.globalAlpha = 1;
    }
    if (effect === "shadow" || effect === "lantern" || effect === "torch") {
      let a = effect === "torch" ? 0.24 : 0.16;
      glow(
        270,
        550,
        340,
        "rgba(238,145,49,.22)",
        a + Math.sin(t * 2.3) ** 2 * 0.15,
      );
      if (effect === "lantern") {
        g.translate(272, 465);
        g.rotate(t * 0.24);
        for (let i = 0; i < 8; i++) {
          g.rotate(Math.PI / 4);
          path(
            [
              [100, 0],
              [156, -12],
              [174, 0],
              [156, 12],
              [100, 0],
            ],
            "rgba(240,176,101,.12)",
            2,
          );
        }
      }
    }
    if (effect === "paper") {
      g.globalAlpha = 0.22;
      g.strokeStyle = "#c4ae89";
      for (let i = 0; i < 5; i++)
        g.strokeRect(14 + i * 2, 14 + i * 2, W - 28 - i * 4, H - 28 - i * 4);
      g.globalAlpha = 1;
    }
    if (effect === "moon") glow(388, 227, 220, "rgba(120,182,215,.13)", 0.45);
    g.restore();
  }
  function over(t, s, p) {
    // Subtle analog vignette and grain; safe-region captions and chapter context.
    const v = g.createRadialGradient(270, 420, 200, 270, 430, 590);
    v.addColorStop(0, "rgba(4,12,20,0)");
    v.addColorStop(1, "rgba(3,8,15,.68)");
    g.fillStyle = v;
    g.fillRect(0, 0, W, H);
    g.globalAlpha = 0.12;
    g.drawImage(grain, 0, 0, W, H);
    g.globalAlpha = 1;
    if (t < 3.8) {
      const fade = 1 - e(cl((t - 2.6) / 1.2));
      g.save();
      g.globalAlpha = fade;
      rect(37, 164, 466, 2, "#d1a86a");
      g.textAlign = "center";
      g.font = "700 30px 'Be Vietnam Pro'";
      g.fillStyle = "#d8be86";
      g.fillText("CHUYỆN KỂ DÂN GIAN", 270, 142);
      g.font = "700 92px 'Playfair Display'";
      g.fillStyle = "#ecd7a6";
      g.strokeStyle = "#101e25";
      g.lineWidth = 3.1;
      g.strokeText(DATA.title, 270, 259);
      g.fillText(DATA.title, 270, 259);
      rect(147, 282, 246, 1.4, "#d6ad6c");
      g.restore();
    }
    if (s.title && p < 0.6 && t > 4) {
      let alpha = e(cl(p * 7)) * (1 - e(cl((p - 0.45) / 0.15)));
      g.save();
      g.globalAlpha = alpha;
      g.font = "700 13px 'Be Vietnam Pro'";
      g.fillStyle = "#ead6a2";
      g.textAlign = "left";
      g.fillText(
        ("0" + (s.segment + 1)).slice(-2) +
          "  /  " +
          s.title.toUpperCase().slice(0, 44),
        36,
        102,
      );
      rect(36, 113, 466, 0.8, "#b6945d");
      g.restore();
    }
    let cue = DATA.cues.find((c) => t >= c.a && t < c.b);
    if (cue && DATA.captions !== false) {
      let fs = 25;
      g.font = "700 " + fs + "px 'Be Vietnam Pro'";
      let words = cue.text.split(" "),
        lines = [],
        cur = "";
      for (let w of words) {
        let n = (cur + " " + w).trim();
        if (cur && g.measureText(n).width > 441) {
          lines.push(cur);
          cur = w;
        } else cur = n;
      }
      if (cur) lines.push(cur);
      if (lines.length > 3) {
        fs = 23;
        g.font = "700 " + fs + "px 'Be Vietnam Pro'";
        lines = [];
        cur = "";
        for (let w of words) {
          let n = (cur + " " + w).trim();
          if (cur && g.measureText(n).width > 452) {
            lines.push(cur);
            cur = w;
          } else cur = n;
        }
        if (cur) lines.push(cur);
      }
      const yy = 762 - lines.length * 15;
      let bg = grad(
        0,
        yy - 36,
        0,
        yy + lines.length * 31 + 20,
        "rgba(6,13,17,.15)",
        "rgba(6,13,17,.80)",
      );
      g.fillStyle = bg;
      g.fillRect(20, yy - 34, 500, lines.length * 31 + 51);
      g.textAlign = "center";
      g.lineJoin = "round";
      g.strokeStyle = "#081317";
      g.lineWidth = 4;
      g.fillStyle = cue.character ? "#f1b578" : "#f5e8ca";
      lines.forEach((l, i) => {
        g.strokeText(l, 270, yy + i * 31);
        g.fillText(l, 270, yy + i * 31);
      });
    }
    if (t > total - 1.05) {
      g.globalAlpha = e(cl((t - total + 1.05) / 1.05));
      g.fillStyle = "#050c13";
      g.fillRect(0, 0, W, H);
      g.globalAlpha = 1;
    }
  }
  function init() {
    stage = document.createElement("canvas");
    stage.width = 1080;
    stage.height = 1920;
    stageCtx = stage.getContext("2d", { alpha: false });
    makeBG("village", village);
    makeBG("room", () => room("room"));
    makeBG("dawn", () => room("dawn"));
    const c = document.createElement("canvas");
    c.width = 540;
    c.height = 960;
    let x = c.getContext("2d");
    let d = x.createImageData(540, 960);
    let rr = rng(204);
    for (let i = 0; i < d.data.length; i += 4) {
      let v = rr() > 0.5 ? 230 : 13;
      d.data[i] = v;
      d.data[i + 1] = v;
      d.data[i + 2] = v;
      d.data[i + 3] = Math.floor(rr() * 35);
    }
    x.putImageData(d, 0, 0);
    grain = c;
    let r = rng(313);
    dust = Array.from({ length: 42 }, () => ({
      x: r() * W,
      y: r() * H,
      s: 0.35 + r() * 1.1,
      a: 0.12 + r() * 0.27,
      p: r() * 10,
      speed: 2 + r() * 7,
    }));
  }
  function draw(t) {
    t = cl(t, 0, total - 1 / 30);
    let s =
      DATA.shots.find((s) => t >= s.start && t < s.end) ||
      DATA.shots[DATA.shots.length - 1];
    let arr = DATA.motion[String(s.index)] || [];
    let i = cl(Math.round((t - s.start) * 30), 0, Math.max(0, arr.length - 1)),
      m = arr[i] || [0, 0, 1, 0, 0, 0, 1, 1];
    let p = cl((t - s.start) / Math.max(0.15, s.end - s.start));
    g = stageCtx;
    g.setTransform(2, 0, 0, 2, 0, 0);
    g.fillStyle = "#0d1821";
    g.fillRect(0, 0, W, H);
    drawScene(s, t, m, p);
    styleEffect(t, s, p);
    over(t, s, p);
    // Adapt the native output canvas to the chosen format; preserve the portrait composition with designed side fill on wider ratios.
    g = ctx;
    g.setTransform(1, 0, 0, 1, 0, 0);
    let cw = canvas.width,
      ch = canvas.height;
    let fit = Math.min(cw / 1080, ch / 1920),
      cover = Math.max(cw / 1080, ch / 1920);
    let fx = (cw - 1080 * fit) / 2,
      fy = (ch - 1920 * fit) / 2;
    g.fillStyle = "#101b24";
    g.fillRect(0, 0, cw, ch);
    if (Math.abs(cw / ch - 9 / 16) > 0.015) {
      g.save();
      g.globalAlpha = 0.25;
      g.filter = "blur(22px) brightness(0.55)";
      g.drawImage(
        stage,
        (cw - 1080 * cover) / 2,
        (ch - 1920 * cover) / 2,
        1080 * cover,
        1920 * cover,
      );
      g.restore();
      let gg = g.createLinearGradient(0, 0, cw, ch);
      gg.addColorStop(0, "rgba(21,37,42,.34)");
      gg.addColorStop(1, "rgba(5,10,16,.65)");
      g.fillStyle = gg;
      g.fillRect(0, 0, cw, ch);
    }
    const filters = {
      noir: "grayscale(1) contrast(1.12)",
      cyan: "sepia(.45) hue-rotate(146deg) saturate(1.3)",
      shadow: "sepia(.66) contrast(1.1)",
      paper: "sepia(.22) contrast(.96) brightness(1.11)",
      mist: "saturate(.65) brightness(1.06)",
      clean: "brightness(1.07) saturate(1.06)",
      vhs: "contrast(1.12) saturate(.86)",
      moon: "hue-rotate(9deg) saturate(.88)",
      torch: "sepia(.25) saturate(1.18)",
    };
    g.save();
    g.filter = filters[profile.effect] || "none";
    g.drawImage(stage, fx, fy, 1080 * fit, 1920 * fit);
    g.restore();
    if (fx > 10) {
      g.strokeStyle = profile.accent + "66";
      g.lineWidth = Math.max(1, ch * 0.0012);
      g.strokeRect(fx, fy, 1080 * fit, 1920 * fit);
    }
  }
  return { init, draw };
})();
