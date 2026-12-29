// Gera os ícones PNG do app instalável durante o build.
// Sem dependência nova: codificador PNG mínimo com zlib do próprio Node.
// Os PNGs gerados ficam fora do Git (public/icons/ no .gitignore).
import { deflateSync } from "node:zlib";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const outDir = join(dirname(fileURLToPath(import.meta.url)), "..", "public", "icons");

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(buffer) {
  let crc = 0xffffffff;
  for (const byte of buffer) crc = CRC_TABLE[(crc ^ byte) & 0xff] ^ (crc >>> 8);
  return (crc ^ 0xffffffff) >>> 0;
}

function chunk(type, data) {
  const length = Buffer.alloc(4);
  length.writeUInt32BE(data.length);
  const body = Buffer.concat([Buffer.from(type, "ascii"), data]);
  const crc = Buffer.alloc(4);
  crc.writeUInt32BE(crc32(body));
  return Buffer.concat([length, body, crc]);
}

function encodePng(size, pixels) {
  const raw = Buffer.alloc(size * (size * 4 + 1));
  for (let y = 0; y < size; y += 1) {
    raw[y * (size * 4 + 1)] = 0;
    pixels.copy(raw, y * (size * 4 + 1) + 1, y * size * 4, (y + 1) * size * 4);
  }
  const ihdr = Buffer.alloc(13);
  ihdr.writeUInt32BE(size, 0);
  ihdr.writeUInt32BE(size, 4);
  ihdr[8] = 8; // profundidade de cor
  ihdr[9] = 6; // RGBA
  return Buffer.concat([
    Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]),
    chunk("IHDR", ihdr),
    chunk("IDAT", deflateSync(raw, { level: 9 })),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

const mix = (a, b, t) => a.map((value, i) => Math.round(value + (b[i] - value) * t));

function distanceToSegment(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1;
  const dy = y2 - y1;
  const lengthSq = dx * dx + dy * dy;
  const t = Math.max(0, Math.min(1, ((px - x1) * dx + (py - y1) * dy) / lengthSq));
  const cx = x1 + t * dx;
  const cy = y1 + t * dy;
  return Math.hypot(px - cx, py - cy);
}

function drawIcon(size, { maskable = false } = {}) {
  const pixels = Buffer.alloc(size * size * 4);
  const scale = maskable ? 0.72 : 0.92;
  const offset = (1 - scale) / 2;
  const u = (value) => (offset + value * scale) * size;
  const radius = maskable ? 0 : size * 0.22;
  const stroke = size * 0.075 * scale + size * 0.01;

  const navy = [8, 13, 24];
  const raised = [23, 35, 56];
  const brand = [79, 140, 255];
  const cyan = [85, 214, 232];
  const green = [63, 185, 80];

  const chevrons = [
    [0.37, 0.3, 0.2, 0.5],
    [0.2, 0.5, 0.37, 0.7],
    [0.63, 0.3, 0.8, 0.5],
    [0.8, 0.5, 0.63, 0.7],
  ].map(([x1, y1, x2, y2]) => [u(x1), u(y1), u(x2), u(y2)]);

  for (let y = 0; y < size; y += 1) {
    for (let x = 0; x < size; x += 1) {
      const index = (y * size + x) * 4;
      // Cantos arredondados fora do maskable.
      const cornerX = Math.min(x, size - 1 - x);
      const cornerY = Math.min(y, size - 1 - y);
      if (
        radius > 0 &&
        cornerX < radius &&
        cornerY < radius &&
        Math.hypot(radius - cornerX, radius - cornerY) > radius
      ) {
        pixels[index + 3] = 0;
        continue;
      }

      let color = mix(raised, navy, (x + y) / (2 * size));
      const glow = Math.max(0, 1 - Math.hypot(x / size - 0.15, y / size - 0.05) / 0.75);
      color = mix(color, brand, glow * 0.28);

      const onChevron = chevrons.some(
        ([x1, y1, x2, y2]) => distanceToSegment(x, y, x1, y1, x2, y2) <= stroke / 2,
      );
      if (onChevron) color = mix(brand, cyan, x / size);

      const square = size * 0.045 * scale + 2;
      if (
        Math.abs(x - u(0.5)) <= square &&
        Math.abs(y - u(0.76)) <= square
      ) {
        color = green;
      }

      pixels[index] = color[0];
      pixels[index + 1] = color[1];
      pixels[index + 2] = color[2];
      pixels[index + 3] = 255;
    }
  }
  return encodePng(size, pixels);
}

mkdirSync(outDir, { recursive: true });
const files = [
  ["icon-192.png", drawIcon(192)],
  ["icon-512.png", drawIcon(512)],
  ["maskable-512.png", drawIcon(512, { maskable: true })],
  ["apple-touch-icon.png", drawIcon(180)],
];
for (const [name, content] of files) writeFileSync(join(outDir, name), content);
console.log(`Ícones do app gerados: ${files.map(([name]) => name).join(", ")}`);
