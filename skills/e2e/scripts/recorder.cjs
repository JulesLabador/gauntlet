const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const CURSOR = () => {
  if (window.__gauntletCursor) return;
  window.__gauntletCursor = true;
  const install = () => {
    const style = document.createElement("style");
    style.textContent = `
#__gc{position:fixed;left:0;top:0;width:24px;height:24px;margin:-2px 0 0 -4px;z-index:2147483647;pointer-events:none;transform:translate(-100px,-100px)}
#__gc svg{width:24px;height:24px;filter:drop-shadow(0 1px 2px rgba(0,0,0,.5))}
.__gr{position:fixed;z-index:2147483646;pointer-events:none;width:40px;height:40px;margin:-20px 0 0 -20px;border-radius:50%;border:3px solid #e5484d;background:rgba(229,72,77,.25);animation:__gr 650ms ease-out forwards}
@keyframes __gr{from{transform:scale(.3);opacity:1}to{transform:scale(1.7);opacity:0}}`;
    document.documentElement.appendChild(style);
    const cursor = document.createElement("div");
    cursor.id = "__gc";
    cursor.innerHTML =
      '<svg viewBox="0 0 24 24"><path d="M4 2v17l4.5-4.5 3 6.5 2.6-1.1-3-6.4H17z" fill="#111" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>';
    document.documentElement.appendChild(cursor);
    const last = window.__gauntletCursorAt;
    if (last) cursor.style.transform = `translate(${last.x}px,${last.y}px)`;
    const move = (e) => {
      window.__gauntletCursorAt = { x: e.clientX, y: e.clientY };
      cursor.style.transform = `translate(${e.clientX}px,${e.clientY}px)`;
    };
    addEventListener("mousemove", move, true);
    addEventListener(
      "mousedown",
      (e) => {
        move(e);
        const ring = document.createElement("div");
        ring.className = "__gr";
        ring.style.left = `${e.clientX}px`;
        ring.style.top = `${e.clientY}px`;
        document.documentElement.appendChild(ring);
        setTimeout(() => ring.remove(), 700);
      },
      true
    );
  };
  if (document.documentElement) install();
  else addEventListener("DOMContentLoaded", install);
};

const browserOptions = { args: ["--force-device-scale-factor=2"] };
const contextOptions = { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 2 };

async function startRecording(page, outFile, { quality = 92 } = {}) {
  await page.context().addInitScript(CURSOR);
  await page.evaluate(CURSOR).catch(() => {});
  const viewport = page.viewportSize();
  const scale = await page.evaluate(() => window.devicePixelRatio);
  const cdp = await page.context().newCDPSession(page);
  const frames = [];
  cdp.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
    frames.push({ data, at: metadata.timestamp });
    cdp.send("Page.screencastFrameAck", { sessionId }).catch(() => {});
  });
  await cdp.send("Page.startScreencast", {
    format: "jpeg",
    quality,
    maxWidth: Math.round(viewport.width * scale),
    maxHeight: Math.round(viewport.height * scale),
    everyNthFrame: 1,
  });

  return async function stopRecording() {
    const endedAt = Date.now() / 1000;
    await cdp.send("Page.stopScreencast").catch(() => {});
    await cdp.detach().catch(() => {});
    if (!frames.length) throw new Error("recorder: no frames captured");
    const width = Buffer.from(frames[0].data, "base64").readUInt16BE(findJpegSof(Buffer.from(frames[0].data, "base64")) + 7);
    if (width < viewport.width * scale) {
      throw new Error(`recorder: frames are ${width}px wide, expected ${viewport.width * scale}; launch with browserOptions and use contextOptions`);
    }
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "gauntlet-rec-"));
    const lines = [];
    frames.forEach((frame, i) => {
      const file = path.join(dir, `${String(i).padStart(6, "0")}.jpg`);
      fs.writeFileSync(file, Buffer.from(frame.data, "base64"));
      const next = i + 1 < frames.length ? frames[i + 1].at : endedAt;
      lines.push(`file '${file}'`, `duration ${Math.max(next - frame.at, 0.001).toFixed(3)}`);
    });
    lines.push(`file '${path.join(dir, `${String(frames.length - 1).padStart(6, "0")}.jpg`)}'`);
    fs.writeFileSync(path.join(dir, "list.txt"), lines.join("\n"));
    fs.mkdirSync(path.dirname(outFile), { recursive: true });
    execFileSync("ffmpeg", [
      "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", path.join(dir, "list.txt"),
      "-vf", "fps=30,scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "slow",
      "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart", outFile,
    ]);
    fs.rmSync(dir, { recursive: true, force: true });
    return outFile;
  };
}

function findJpegSof(jpeg) {
  for (let i = 2; i < jpeg.length - 9; ) {
    const marker = jpeg[i + 1];
    if (marker >= 0xc0 && marker <= 0xc2) return i;
    i += 2 + jpeg.readUInt16BE(i + 2);
  }
  throw new Error("recorder: unreadable frame");
}

async function click(page, locator, { pause = 600 } = {}) {
  await locator.scrollIntoViewIfNeeded();
  const box = await locator.boundingBox();
  if (!box) throw new Error("recorder.click: element has no box");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 20 });
  await page.waitForTimeout(250);
  await locator.click();
  await page.waitForTimeout(pause);
}

module.exports = { browserOptions, click, contextOptions, startRecording };
