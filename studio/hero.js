(() => {
  const canvas = document.querySelector(".mg-hero-canvas");
  if (!canvas) return;
  window.mouseguardHero?.();

  const context = canvas.getContext("2d");
  const background = document.createElement("canvas");
  const plane = background.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M 7 84 C 13 82 16 68 23 69 S 27 77 35 70 S 41 45 49 49 S 57 57 63 44 S 72 19 78 25 S 84 32 93 12");
  const length = path.getTotalLength();
  const points = Array.from({length: 180}, (_, index) => path.getPointAtLength(length * index / 179));
  const cycle = 8400;
  let drawing = 0;
  let shown = false;
  let width = 0;
  let height = 0;
  let theme;
  let cssBackground;

  function projection(point) {
    return [22 + (width - 44) * point.x / 100, 13 + (height - 35) * point.y / 100];
  }

  function line(ctx, list, ink, thickness) {
    ctx.beginPath();
    for (const [index, point] of list.entries()) {
      const [x, y] = projection(point);
      if (index === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = ink;
    ctx.lineWidth = thickness;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.stroke();
  }

  function endpoint(ctx, point, ink) {
    const [x, y] = projection(point);
    ctx.beginPath();
    ctx.arc(x, y, 4, 0, Math.PI * 2);
    ctx.fillStyle = cssBackground;
    ctx.fill();
    ctx.strokeStyle = ink;
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }

  function measure() {
    const ratio = Math.min(2, window.devicePixelRatio || 1);
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    if (!width || !height) return;
    canvas.width = background.width = Math.round(width * ratio);
    canvas.height = background.height = Math.round(height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    plane.setTransform(ratio, 0, 0, ratio, 0, 0);
    const style = getComputedStyle(canvas);
    theme = Object.fromEntries(["floor", "grid", "detail", "path", "ghost", "cursor"]
      .map(name => [name, style.getPropertyValue("--canvas-" + name).trim()]));
    cssBackground = theme.floor;
    plane.fillStyle = cssBackground;
    plane.fillRect(0, 0, width, height);
    plane.strokeStyle = theme.grid;
    plane.lineWidth = 1;
    plane.beginPath();
    const step = width > 430 ? 28 : 21;
    for (let x = 22.5; x < width - 12; x += step) {
      plane.moveTo(x, 13);
      plane.lineTo(x, height - 22);
    }
    for (let y = 13.5; y < height - 17; y += step) {
      plane.moveTo(22, y);
      plane.lineTo(width - 14, y);
    }
    plane.stroke();
    plane.fillStyle = theme.detail;
    plane.font = "10px ui-monospace, monospace";
    plane.fillText("X", width - 20, height - 8);
    plane.fillText("Y", 10, 20);
    line(plane, points, theme.ghost, 1.35);
    endpoint(plane, points[0], theme.path);
    paint(reduced.matches ? 1 : 0.75);
  }

  function paint(fraction) {
    if (!width || !height) return;
    context.drawImage(background, 0, 0, width, height);
    const step = Math.max(1, Math.round(fraction * (points.length - 1)));
    line(context, points.slice(0, step + 1), theme.path, 2.7);
    const [x, y] = projection(points[step]);
    context.strokeStyle = theme.path;
    context.lineWidth = 1;
    context.beginPath();
    context.arc(x, y, 7.5, 0, Math.PI * 2);
    context.stroke();
    context.beginPath();
    context.moveTo(x + 2, y + 2);
    context.lineTo(x + 19, y + 11);
    context.lineTo(x + 12, y + 13);
    context.lineTo(x + 14, y + 20);
    context.lineTo(x + 10, y + 21);
    context.lineTo(x + 7, y + 14);
    context.lineTo(x + 4, y + 18);
    context.closePath();
    context.fillStyle = theme.cursor;
    context.fill();
    context.lineWidth = 1.4;
    context.strokeStyle = theme.floor;
    context.stroke();
  }

  let start = 0;
  function animate(now) {
    if (!shown || reduced.matches || document.hidden) {
      drawing = 0;
      if (reduced.matches) paint(1);
      return;
    }
    if (!start) start = now - cycle * 0.45;
    const progress = Math.min(1, ((now - start) % cycle) / 6200);
    paint(0.06 + progress * 0.94);
    drawing = requestAnimationFrame(animate);
  }

  function sync() {
    if (!drawing && shown && !document.hidden && !reduced.matches) {
      drawing = requestAnimationFrame(animate);
    } else if (reduced.matches) {
      paint(1);
    }
  }

  const resize = new ResizeObserver(measure);
  resize.observe(canvas);
  const observer = new IntersectionObserver(([entry]) => {
    shown = entry.isIntersecting;
    sync();
  });
  observer.observe(canvas);
  reduced.addEventListener("change", sync);
  document.addEventListener("visibilitychange", sync);
  window.mouseguardHero = () => {
    resize.disconnect();
    observer.disconnect();
    cancelAnimationFrame(drawing);
    reduced.removeEventListener("change", sync);
    document.removeEventListener("visibilitychange", sync);
  };
})();
