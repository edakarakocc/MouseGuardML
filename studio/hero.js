(() => {
  const canvas = document.querySelector(".mg-hero-canvas");
  if (!canvas) return;
  window.mouseguardHero?.();
  const ctx = canvas.getContext("2d");
  const backdrop = document.createElement("canvas");
  const bg = backdrop.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const ns = "http://www.w3.org/2000/svg";
  const tracks = [
    ["human", "M 0 80 C 7 80 10 20 19 29 S 29 75 37 65 S 48 16 56 28 S 61 47 69 36 S 80 12 87 22 S 93 55 100 45"],
    ["moderate", "M 0 78 L 29 55 L 47 55 L 70 40 L 100 21"],
    ["advanced", "M 0 80 C 14 65 15 19 31 30 S 52 75 63 48 S 76 17 100 20"],
  ].map(([key, shape]) => {
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", shape);
    const length = path.getTotalLength();
    return {key, title: canvas.dataset[key], points: Array.from({length: 145},
      (_, index) => path.getPointAtLength(length * index / 144))};
  });

  let frame = 0, visible = false, start = 0, width = 0, height = 0, left = 0;
  let theme;

  function point(pos, lane) {
    const stride = height / tracks.length;
    return [left + (width - left - 30) * pos.x / 100,
      lane * stride + 13 + (stride - 26) * pos.y / 100];
  }

  function line(surface, points, lane, end, color, size) {
    surface.beginPath();
    for (let index = 0; index <= end; index++) {
      const [x, y] = point(points[index], lane);
      if (index === 0) surface.moveTo(x, y); else surface.lineTo(x, y);
    }
    surface.lineWidth = size;
    surface.lineJoin = surface.lineCap = "round";
    surface.strokeStyle = color;
    surface.stroke();
  }

  function mark(surface, x, y, ink, radius, square = false) {
    surface.fillStyle = ink;
    if (square) surface.fillRect(x - radius, y - radius, radius * 2, radius * 2);
    else {
      surface.beginPath();
      surface.arc(x, y, radius, 0, Math.PI * 2);
      surface.fill();
    }
  }

  function paint(ratio) {
    if (!width || !height) return;
    ctx.drawImage(backdrop, 0, 0, width, height);
    tracks.forEach(({points, key}, lane) => {
      let progress = ratio;
      if (key === "human") progress = ratio + Math.sin(ratio * Math.PI * 6) * .036;
      if (key === "moderate") progress = Math.floor(ratio * 16) / 16;
      if (key === "advanced") progress = ratio + Math.sin(ratio * Math.PI * 2) * .04;
      const end = Math.max(0, Math.min(144, Math.round(progress * 144)));
      const ink = theme[key];
      line(ctx, points, lane, end, ink, 2.25);
      if (key === "moderate") {
        for (let i = 0; i <= end; i += 9) mark(ctx, ...point(points[i], lane), ink, 1.7, true);
      }
      const [x, y] = point(points[end], lane);
      mark(ctx, x, y, ink, 4);
      ctx.beginPath();
      ctx.moveTo(x + 2, y + 3);
      ctx.lineTo(x + 13, y + 9);
      ctx.lineTo(x + 8, y + 10);
      ctx.lineTo(x + 10, y + 15);
      ctx.lineTo(x + 7, y + 16);
      ctx.lineTo(x + 5, y + 11);
      ctx.lineTo(x + 2, y + 14);
      ctx.closePath();
      ctx.fillStyle = theme.cursor;
      ctx.fill();
      ctx.strokeStyle = theme.floor;
      ctx.lineWidth = 1.3;
      ctx.stroke();
    });
  }

  function resize() {
    const pixel = Math.min(2, devicePixelRatio || 1);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    if (!width || !height) return;
    left = width < 400 ? 91 : 125;
    canvas.width = backdrop.width = Math.round(width * pixel);
    canvas.height = backdrop.height = Math.round(height * pixel);
    ctx.setTransform(pixel, 0, 0, pixel, 0, 0);
    bg.setTransform(pixel, 0, 0, pixel, 0, 0);
    const style = getComputedStyle(canvas);
    theme = Object.fromEntries(["floor", "grid", "cursor", "human", "moderate", "advanced"]
      .map(key => [key, style.getPropertyValue("--canvas-" + key).trim()]));
    bg.fillStyle = theme.floor;
    bg.fillRect(0, 0, width, height);
    bg.strokeStyle = theme.grid;
    bg.beginPath();
    const stride = height / tracks.length;
    for (let x = left + .5; x < width - 16; x += 24) {
      bg.moveTo(x, 0);
      bg.lineTo(x, height);
    }
    for (let lane = 1; lane < tracks.length; lane++) {
      bg.moveTo(0, stride * lane + .5);
      bg.lineTo(width, stride * lane + .5);
    }
    bg.stroke();
    bg.font = "700 " + (width < 400 ? "10px" : "12px") + " Manrope, sans-serif";
    bg.textBaseline = "middle";
    tracks.forEach(({title, key, points}, lane) => {
      const color = theme[key];
      bg.globalAlpha = .24;
      line(bg, points, lane, 144, color, 1.4);
      bg.globalAlpha = 1;
      const y = (lane + .5) * stride;
      mark(bg, 15, y, color, 3);
      bg.fillText(title, 24, y);
    });
    paint(reduced.matches ? 1 : .58);
  }

  function animate(now) {
    if (!visible || reduced.matches || document.hidden) {
      frame = 0;
      if (reduced.matches) paint(1);
      return;
    }
    if (!start) start = now - 2200;
    paint(Math.min(1, ((now - start) % 7900) / 5900));
    frame = requestAnimationFrame(animate);
  }

  function sync() {
    if (reduced.matches) paint(1);
    else if (visible && !document.hidden && !frame) frame = requestAnimationFrame(animate);
  }

  const resizeObserver = new ResizeObserver(resize);
  const intersection = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; sync(); });
  resizeObserver.observe(canvas);
  intersection.observe(canvas);
  reduced.addEventListener("change", sync);
  document.addEventListener("visibilitychange", sync);
  window.mouseguardHero = () => {
    resizeObserver.disconnect();
    intersection.disconnect();
    cancelAnimationFrame(frame);
    reduced.removeEventListener("change", sync);
    document.removeEventListener("visibilitychange", sync);
  };
})();
