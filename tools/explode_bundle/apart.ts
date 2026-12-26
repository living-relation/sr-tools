// Rows clear of each other on the paper (ADR-348). sparkCAD's planner gets every piece off the machine, but in the drawing's
// exploded view a small piece may still stand in front of a big one, for example inside the outline of an open frame. Such a
// piece goes further along its last step, or takes one more step along a model axis, whichever makes the picture grow least.
import { type CadModel, type Vec3 } from './iap/data/cad-model';
import { modelSize } from './lines';

/** Where the drawing's exploded views look from (sheet2d/project.py, 'trimetric'), toward the viewer, Z up. */
const LOOK: Vec3 = [1, -1, 0.85];
/** Cells across the model in the rough pictures the pieces are compared in. */
const CELLS = 110;
/** How much of the smaller piece another may cover. */
const COVERED = 0.05;
/** Cells left free round a piece that has to go further, for its balloon's line. */
const ROOM = 5;
const REACH = 1.6; // the longest extra way, in model sizes
const AXES: Vec3[] = [[0, 0, 1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, -1]];

type Box = readonly [number, number, number, number, number, number];
interface Shape { x: number; y: number; w: number; h: number; on: Uint8Array; area: number }

const unit = (v: Vec3): Vec3 => { const n = Math.hypot(...v); return [v[0] / n, v[1] / n, v[2] / n]; };
const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const sum = (steps: readonly Vec3[]): Vec3 => steps.reduce<Vec3>((a, s) => [a[0] + s[0], a[1] + s[1], a[2] + s[2]], [0, 0, 0]);

const back = unit(LOOK);
const right = unit([-back[1], back[0], 0]);
const up: Vec3 = [back[1] * right[2] - back[2] * right[1], back[2] * right[0] - back[0] * right[2], back[0] * right[1] - back[1] * right[0]];

/** A piece's outline in the view, filled: a cell with the piece on both sides of it, along the row and the column, is in it. */
function outline(p: CadModel['parts'][number], cell: number): Shape {
  const n = p.positions.length / 3;
  const u = new Float64Array(n);
  const v = new Float64Array(n);
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (let i = 0; i < n; i++) {
    const at: Vec3 = [p.positions[3 * i]!, p.positions[3 * i + 1]!, p.positions[3 * i + 2]!];
    u[i] = dot(at, right) / cell;
    v[i] = dot(at, up) / cell;
    x0 = Math.min(x0, u[i]!); x1 = Math.max(x1, u[i]!); y0 = Math.min(y0, v[i]!); y1 = Math.max(y1, v[i]!);
  }
  const [x, y] = [Math.floor(x0), Math.floor(y0)];
  const [w, h] = [Math.floor(x1) - x + 1, Math.floor(y1) - y + 1];
  const hit = new Uint8Array(w * h);
  for (let t = 0; t < p.index.length; t += 3) {
    const [a, b, c] = [p.index[t]!, p.index[t + 1]!, p.index[t + 2]!];
    const long = Math.max(Math.abs(u[a]! - u[b]!), Math.abs(v[a]! - v[b]!), Math.abs(u[b]! - u[c]!), Math.abs(v[b]! - v[c]!), Math.abs(u[a]! - u[c]!), Math.abs(v[a]! - v[c]!));
    const k = Math.ceil(long * 1.5) || 1;
    for (let i = 0; i <= k; i++) for (let j = 0; i + j <= k; j++) {
      const [f, g] = [i / k, j / k];
      hit[(Math.floor(v[a]! + f * (v[b]! - v[a]!) + g * (v[c]! - v[a]!)) - y) * w + Math.floor(u[a]! + f * (u[b]! - u[a]!) + g * (u[c]! - u[a]!)) - x] = 1;
    }
  }
  const on = new Uint8Array(w * h).fill(1);
  const line = (from: number, by: number, count: number) => {
    let [a, b] = [0, count - 1];
    while (a < count && !hit[from + a * by]) on[from + a++ * by] = 0;
    while (b >= a && !hit[from + b * by]) on[from + b-- * by] = 0;
  };
  for (let r = 0; r < h; r++) line(r * w, 1, w);
  for (let c = 0; c < w; c++) line(c, w, h);
  return { x, y, w, h, on, area: on.reduce((s, o) => s + o, 0) };
}

/** The same outline with `ROOM` round it. */
function wider(s: Shape): Shape {
  const [w, h] = [s.w + 2 * ROOM, s.h + 2 * ROOM];
  const on = new Uint8Array(w * h);
  for (let y = 0; y < s.h; y++) for (let x = 0; x < s.w; x++) if (s.on[y * s.w + x]) {
    for (let r = 0; r <= 2 * ROOM; r++) on.fill(1, (y + r) * w + x, (y + r) * w + x + 2 * ROOM + 1);
  }
  return { x: s.x - ROOM, y: s.y - ROOM, w, h, on, area: s.area };
}

function covered(a: Shape, da: readonly number[], b: Shape, db: readonly number[]): number {
  const [ax, ay, bx, by] = [a.x + da[0]!, a.y + da[1]!, b.x + db[0]!, b.y + db[1]!];
  let n = 0;
  for (let y = Math.max(ay, by); y < Math.min(ay + a.h, by + b.h); y++) for (let x = Math.max(ax, bx); x < Math.min(ax + a.w, bx + b.w); x++) {
    n += a.on[(y - ay) * a.w + x - ax]! & b.on[(y - by) * b.w + x - bx]!;
  }
  return n / Math.max(1, Math.min(a.area, b.area));
}

const boxOf = (p: CadModel['parts'][number]): Box => {
  const b = [Infinity, Infinity, Infinity, -Infinity, -Infinity, -Infinity];
  for (let i = 0; i < p.positions.length; i++) {
    b[i % 3] = Math.min(b[i % 3]!, p.positions[i]!);
    b[3 + (i % 3)] = Math.max(b[3 + (i % 3)]!, p.positions[i]!);
  }
  return b as unknown as Box;
};
const moved = (b: Box, d: Vec3): Box => [b[0] + d[0], b[1] + d[1], b[2] + d[2], b[3] + d[0], b[4] + d[1], b[5] + d[2]];
const swept = (b: Box, d: Vec3): Box => [Math.min(b[0], b[0] + d[0]), Math.min(b[1], b[1] + d[1]), Math.min(b[2], b[2] + d[2]),
  Math.max(b[3], b[3] + d[0]), Math.max(b[4], b[4] + d[1]), Math.max(b[5], b[5] + d[2])];
const meet = (a: Box, b: Box, gap: number) => a[0] < b[3] - gap && b[0] < a[3] - gap && a[1] < b[4] - gap && b[1] < a[4] - gap && a[2] < b[5] - gap && b[2] < a[5] - gap;

/**
 * The planner's steps with every piece clear of the others in the view. `listed`: the model with one part per piece;
 * `own`: the parts of `model` a piece stands for. A piece with no clear place keeps its steps, and so does one that stays put.
 */
export function clearOnPaper(model: CadModel, listed: CadModel, own: (id: string) => readonly string[], paths: ReadonlyMap<string, Vec3[]>): Map<string, Vec3[]> {
  const out = new Map(paths);
  const size = modelSize(model);
  const cell = size / CELLS;
  const flat = (d: Vec3): [number, number] => [Math.round(dot(d, right) / cell), Math.round(dot(d, up) / cell)];
  const shapes = new Map(listed.parts.map((p) => [p.id, outline(p, cell)] as const));
  const solid = new Map(model.parts.map((p) => [p.id, boxOf(p)] as const));
  const boxes = new Map(listed.parts.map((p) => [p.id, own(p.id).map((id) => solid.get(id)!)] as const));
  const at = (id: string) => sum(out.get(id) ?? []);
  const frame = (skip?: string, d?: Vec3) => {
    let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
    for (const [id, s] of shapes) {
      const [x, y] = flat(id === skip ? d! : at(id));
      x0 = Math.min(x0, s.x + x); y0 = Math.min(y0, s.y + y); x1 = Math.max(x1, s.x + x + s.w); y1 = Math.max(y1, s.y + y + s.h);
    }
    return [x1 - x0, y1 - y0] as const;
  };
  const clear = (id: string, d: Vec3, mine: Shape = shapes.get(id)!) => {
    const here = flat(d);
    for (const [other, s] of shapes) if (other !== id && s.area >= mine.area && covered(mine, here, s, flat(at(other))) > COVERED) return false;
    return true;
  };
  const moving = [...shapes].filter(([id]) => out.get(id)?.length).sort((a, b) => b[1].area - a[1].area).map(([id]) => id);
  for (const id of moving) {
    const steps = out.get(id)!;
    const end = at(id);
    if (clear(id, end)) continue;
    const roomy = wider(shapes.get(id)!);
    const mine = boxes.get(id)!.map((b) => moved(b, end));
    const rest = [...boxes].filter(([o]) => o !== id).flatMap(([o, bs]) => bs.map((b) => moved(b, at(o)))).filter((b) => !mine.some((m) => meet(m, b, cell / 10)));
    const last = unit(steps[steps.length - 1]!);
    const [w, h] = frame();
    let best: { cost: number; way: Vec3[] } | null = null;
    for (const axis of AXES) {
      const along = dot(axis, last);
      if (steps.some((step) => dot(axis, unit(step)) < -0.9)) continue; // back the way it came
      for (let k = 0.04; k <= REACH; k += 0.04) {
        const d: Vec3 = [axis[0] * k * size, axis[1] * k * size, axis[2] * k * size];
        if (mine.some((m) => rest.some((b) => meet(swept(m, d), b, cell / 10)))) break;
        const to: Vec3 = [end[0] + d[0], end[1] + d[1], end[2] + d[2]];
        if (!clear(id, to, roomy)) continue;
        const [fw, fh] = frame(id, to);
        const cost = k * 0.5 + 2 * (Math.max(fw / w, 1) * Math.max(fh / h, 1) - 1) + (along > 0.9 ? 0 : 0.1);
        if (!best || cost < best.cost) {
          const final = steps[steps.length - 1]!;
          best = { cost, way: along > 0.9 ? [...steps.slice(0, -1), [final[0] + d[0], final[1] + d[1], final[2] + d[2]]] : [...steps, d] };
        }
        break;
      }
    }
    if (best) out.set(id, best.way);
  }
  return out;
}
