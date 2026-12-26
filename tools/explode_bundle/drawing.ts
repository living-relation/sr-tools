// The drawing's exploded views (ADR-123, ADR-108 Phase 3): sparkCAD's own explode planner, run on the engine's view
// copy of the model, and the smart explode lines the sparkCAD viewer draws, worked out for every exploded view the
// drawing offers. Only calls into sparkCAD's code (iap/): the planner, the groups and the lines are the viewer's,
// never a copy, so a drawing's exploded view and the viewer's show the same explode (one path per result).
//
// The engine (vieweng/explode_copy.py) writes the view copy with one glTF node per solid, in the engine's solid
// order, so part id `p<i>` is the engine's solid i. The engine moves the solids and draws the lines on the sheet.
import { type CadModel, type Vec3 } from './iap/data/cad-model';
import { readViewCopy } from './iap/data/view-copy';
import { EXPLODE_FILE_VERSION, modelKey } from './iap/data/explode-file';
import { type AutoGroup, autoGroups, listedGroup, rigidPaths, subModel } from './iap/data/explode-groups';
import { planExplode } from './iap/data/explode-plan';
import { type LineMode } from './iap/data/explode-steps';
import { clearOnPaper } from './apart';
import { type Block, centres, linesOf, modelSize } from './lines';

export { EXPLODE_FILE_VERSION };

/** One exploded view the drawing can place. */
export interface DrawingVariant {
  /** 'all' (subassemblies move as blocks), 'parts' (every row of the parts list its own way) or 'g:<group id>' */
  id: string;
  label: string;
  /** the parts it shows; null = every part */
  partIds: string[] | null;
  /** each shown part's steps at full explode (mm, model axes) */
  paths: [string, Vec3[]][];
  /** smart explode lines at full explode, per line mode, as 3D polylines (mm, model axes) */
  lines: Record<Exclude<LineMode, 'off'>, Vec3[][]>;
  /** each screw's held parts (the line rule that runs a screw's line through the holes it holds, ADR-111) */
  holds: [string, string[]][];
  /** what moves as one block in this view (one line each): the pieces, and the subassemblies whose parts are listed */
  blocks: Block[];
}

export interface DrawingExplode {
  /** sparkCAD's explode file version: a drawing planned by another version is planned again */
  version: number;
  /** modelKey() of the view copy it was planned from */
  model: string;
  parts: number;
  seconds: number;
  variants: DrawingVariant[];
}

/**
 * What moves in one piece, from the drawing's parts list (ADR-348, sheet2d/bompieces.py): a sub-assembly, a bought part of
 * many pieces, a part of several bodies. `id` is its first solid's part id.
 */
export interface Piece {
  id: string;
  /** its solids' part ids (`p<i>`) */
  parts: readonly string[];
}

/** The solid a part id stands for: a split piece `p<i>.<k>` is part of solid `p<i>`. */
const solidOf = (id: string) => id.replace(/\.\d+$/, '');

type Node = CadModel['root'];
type Part = CadModel['parts'][number];

const idsUnder = (n: Node): string[] => [...n.partIds, ...n.children.flatMap(idsUnder)];

/** Several parts as one: their triangles in one mesh, so sparkCAD's planner sees one part and cannot take it apart. */
function joined(parts: readonly Part[]): Part {
  const positions = new Float32Array(parts.reduce((n, p) => n + p.positions.length, 0));
  const index = new Uint32Array(parts.reduce((n, p) => n + p.index.length, 0));
  const faces: { first: number; last: number }[] = [];
  let at = 0;
  let from = 0;
  for (const p of parts) {
    positions.set(p.positions, at);
    for (let i = 0; i < p.index.length; i++) index[from + i] = p.index[i]! + at / 3;
    for (const f of p.faces) faces.push({ ...f, first: f.first + from / 3, last: f.last + from / 3 });
    at += p.positions.length;
    from += p.index.length;
  }
  return { ...parts[0]!, positions, normals: null, index, faces };
}

/**
 * The model as its parts list has it: every piece one part, under the id of its first solid, at the place in the tree that
 * holds all of it. `members`: the model's own part ids of each part that stands for several.
 */
function asListed(model: CadModel, pieces: readonly Piece[]): { model: CadModel; members: Map<string, string[]> } {
  const unit = new Map<string, string>(); // solid -> the id it goes under
  for (const p of pieces) for (const s of p.parts) unit.set(s, p.parts[0]!);
  const of = (id: string) => unit.get(solidOf(id)) ?? solidOf(id);
  const all = new Map<string, Part[]>();
  for (const p of model.parts) all.set(of(p.id), [...(all.get(of(p.id)) ?? []), p]);
  const members = new Map([...all].filter(([, ps]) => ps.length > 1).map(([id, ps]) => [id, ps.map((p) => p.id)] as const));
  if (!members.size) return { model, members };
  const placed = new Set<string>();
  const walk = (n: Node): Node => {
    const children = n.children.map(walk).filter((c) => c.partIds.length || c.children.length);
    const here = new Map<string, number>();
    for (const id of idsUnder(n)) here.set(of(id), (here.get(of(id)) ?? 0) + 1);
    const partIds = [...here].filter(([id, k]) => !placed.has(id) && k === all.get(id)!.length).map(([id]) => id);
    for (const id of partIds) placed.add(id);
    return { ...n, children, partIds };
  };
  return { model: { ...model, root: walk(model.root), parts: [...all].map(([id, ps]) => (ps.length > 1 ? { ...joined(ps), id } : ps[0]!)) }, members };
}

/** Points the planner looks from on each piece. A whole sub-assembly needs more of them than a part (sparkCAD's own 240). */
const SAMPLES = 240;
const SAMPLES_MOST = 2000;
const SAMPLES_ALL = 48000;

/**
 * Plan a view copy and work out every exploded view the drawing offers. `hardware` lists the part ids the engine
 * counts as hardware (screws, nuts...; a split piece `p<i>.<k>` counts as its solid `p<i>`), so a group of hardware only is
 * not offered as its own view. `pieces`: what the parts list has as one row, never taken apart (ADR-348).
 */
export function planDrawing(
  bytes: ArrayBuffer,
  fileName: string,
  hardware: readonly string[] = [],
  pieces: readonly Piece[] = [],
): DrawingExplode {
  const t0 = Date.now();
  const model = readViewCopy(bytes, fileName);
  const { model: listed, members } = asListed(model, pieces);
  const samples = members.size ? Math.min(SAMPLES_MOST, Math.max(SAMPLES, Math.round(SAMPLES_ALL / listed.parts.length))) : SAMPLES;
  const own = (ids: readonly string[]) => ids.flatMap((id) => members.get(id) ?? [id]);
  const home = centres(model);
  const near = modelSize(model) * 0.04; // the viewer's line tolerance (cad-scene.ts: size * 0.04)
  const hw = new Set(hardware);
  const subs = autoGroups(listed);
  const allIds = listed.parts.map((p) => p.id);
  const variants: DrawingVariant[] = [];
  const plan = (m: CadModel) => planExplode(m, { up: [0, 0, 1], samples });
  const add = (id: string, label: string, got: ReturnType<typeof plan>, shown: string[], groups: readonly AutoGroup[], all: boolean) => {
    if (!got) return;
    const steps = groups.length ? rigidPaths(got.paths, groups) : got.paths;
    const inGroup = new Set(groups.flatMap((g) => g.partIds));
    const blocks: Block[] = [...groups.map((g) => ({ id: g.id, partIds: own(g.partIds) })),
      ...shown.filter((p) => members.has(p) && !inGroup.has(p)).map((p) => ({ id: p, partIds: members.get(p)! }))];
    const paths = new Map<string, Vec3[]>();
    for (const p of shown) if (steps.has(p)) for (const m of own([p])) paths.set(m, steps.get(p)!);
    const keep = new Set(shown);
    const holds = [...got.holds].filter(([p]) => keep.has(p));
    variants.push({ id, label, partIds: all ? null : own(shown), paths: [...paths],
                    lines: linesOf(paths, own(shown), home, near, new Map(holds), blocks), holds, blocks });
  };
  const got = plan(listed);
  const whole = got && members.size ? { ...got, paths: clearOnPaper(model, listed, (id) => own([id]), got.paths) } : got;
  add('all', 'Exploded', whole, allIds, subs, true);
  if (subs.length) add('parts', 'Exploded, every item', whole, allIds, [], true);
  for (const sub of subs) {
    if (!listedGroup(sub, (id) => hw.has(solidOf(id)), () => false)) continue;
    add(`g:${sub.id}`, `Exploded: ${sub.name}`, plan(subModel(listed, sub.partIds)), [...sub.partIds], [], false);
  }
  return { version: EXPLODE_FILE_VERSION, model: modelKey(model), parts: model.parts.length,
           seconds: Math.round((Date.now() - t0) / 100) / 10, variants };
}
