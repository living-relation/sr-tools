"""Test only (work PC): the required Fusion settings of sr-tools PR 470 (ADR-374) in the running work Fusion.
Beside this file: fusion_settings.py from the branch. mode.txt picks the step. Result: tl-<mode>.json. Never touches a design it did not make.
settings = read, set, read back, time it, also from inside a Fusion event | again = only read (after a restart)
make = two made-up parts and an assembly of them, saved in SRDP_SCRATCH_R | edit = edit one part in place, who gets a new version
close = close this kit's files unsaved (an empty second design is opened first: closing the last one crashed Fusion)"""
import adsk.core, adsk.fusion, importlib.util, json, os, time, traceback
HERE = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else r'C:\Users\Administrator\Projects\_scratch\timeless'
IDS = ('EIPContextType2', 'DefaultNewComponentType', 'NewComponentRelationshipBehavior')
TAG = 'TIMELESS TRY '
OUT, KEEP = {}, []
app = adsk.core.Application.get()


def lib():
    spec = importlib.util.spec_from_file_location('tl_fusion_settings', os.path.join(HERE, 'fusion_settings.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def wait(s, until=lambda: False):
    end = time.time() + s
    while time.time() < end and not until():
        adsk.doEvents(); time.sleep(.05)


def raw():
    out = {}
    for i in IDS:
        try: out[i] = app.executeTextCommand('Options.Get ' + i)
        except Exception as e: out[i] = 'ERR %s' % e
    return out


def design(doc): return adsk.fusion.Design.cast(doc.products.itemByProductType('DesignProductType'))
def versions(docs): return {d.name: [d.dataFile.versionNumber, d.dataFile.latestVersionNumber, d.isModified] for d in docs}


def settings():
    fs = lib()
    OUT['before'] = raw()
    w = fs.Watch(lambda: app.preferences, lambda t: app.executeTextCommand(t))
    t = time.perf_counter(); OUT['first check'] = w.check(); OUT['first check ms'] = round((time.perf_counter() - t) * 1000, 1)
    OUT['missing'] = w.missing(); OUT['after'] = raw()
    times = []
    for _ in range(30):
        t = time.perf_counter(); w.check(); times.append((time.perf_counter() - t) * 1000)
    OUT['30 more checks ms, middle and worst'] = [round(sorted(times)[15], 1), round(max(times), 1)]
    times = []
    for _ in range(30):
        t = time.perf_counter(); fs.enforce(app.preferences); times.append((time.perf_counter() - t) * 1000)
    OUT['the three old settings alone ms'] = [round(sorted(times)[15], 1), round(max(times), 1)]

    class Up(adsk.core.DocumentEventHandler):
        def notify(self, args):
            t = time.perf_counter()
            try: OUT['inside a Fusion event'] = [r['state'] for r in w.check()]
            except Exception: OUT['inside a Fusion event'] = traceback.format_exc()[-400:]
            OUT['inside a Fusion event ms'] = round((time.perf_counter() - t) * 1000, 1)
    h = Up(); KEEP.append(h); app.documentActivated.add(h)
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    wait(4, lambda: 'inside a Fusion event ms' in OUT)
    app.documentActivated.remove(h)


def again(): OUT['now'] = raw()


def folder():
    for p in app.data.dataProjects.asArray():
        f = p.rootFolder.dataFolders.itemByName('SRDP_SCRATCH_R')
        if f: return f
        for sub in p.rootFolder.dataFolders.asArray():
            f = sub.dataFolders.itemByName('SRDP_SCRATCH_R')
            if f: return f
    raise LookupError('SRDP_SCRATCH_R not found')


def make():
    to = folder(); OUT['folder'] = to.name; files = []
    for name, w in (('PLATE', 4), ('BRACKET', 2)):
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType); d = design(doc)
        root = d.rootComponent; sk = root.sketches.add(root.xYConstructionPlane)
        sk.sketchCurves.sketchLines.addTwoPointRectangle(adsk.core.Point3D.create(0, 0, 0), adsk.core.Point3D.create(w, 3, 0))
        root.features.extrudeFeatures.addSimple(sk.profiles.item(0), adsk.core.ValueInput.createByString('10 mm'), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        doc.saveAs(TAG + name, to, 'made-up test part', ''); wait(60, lambda: doc.dataFile is not None and doc.dataFile.isComplete); files.append(doc)
    asm = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
    try: design(asm).designIntent = 1
    except Exception as e: OUT['design intent'] = str(e)
    asm.saveAs(TAG + 'FRAME', to, 'made-up test assembly', ''); wait(60, lambda: asm.dataFile is not None and asm.dataFile.isComplete)
    for k, doc in enumerate(files):
        m = adsk.core.Matrix3D.create(); m.translation = adsk.core.Vector3D.create(k * 6, 0, 0)
        design(asm).rootComponent.occurrences.addByInsert(doc.dataFile, m, True)
    asm.save('two parts in'); wait(20)
    OUT['versions'] = versions(files + [asm])


def edit():
    docs = {d.name.split(' v')[0]: d for d in app.documents if d.name.startswith(TAG)}
    asm = docs[TAG + 'FRAME']; asm.activate(); wait(2); d = design(asm)
    occ = [o for o in d.rootComponent.occurrences if 'BRACKET' in o.component.name][0]
    near = [o for o in d.rootComponent.occurrences if 'PLATE' in o.component.name][0]
    bracket = [r.referencedDocument for r in asm.allDocumentReferences if 'BRACKET' in r.referencedDocument.name][0]
    look = lambda: {'assembly': versions([asm]), 'part': versions([bracket]), 'assembly timeline': d.timeline.count if d.designType == 1 else None,
                    'needs update': [(r.referencedDocument.name, r.isOutOfDate) for r in asm.allDocumentReferences]}
    steps = OUT['steps'] = []
    steps.append(['start', look()])
    occ.activate(); wait(3); steps.append(['editing in place', look()])
    p = design(bracket).allParameters
    try: [q for q in p if q.expression == '10 mm'][0].expression = '12 mm'; wait(2); steps.append(['plain change', look()])
    except Exception: steps.append(['plain change failed', traceback.format_exc()[-300:]])
    try:
        comp = occ.component; sk = comp.sketches.add(comp.xYConstructionPlane, occ)
        got = sk.project(near.bRepBodies.item(0).edges.item(0)); wait(3)
        steps.append(['tied to the plate next to it', {'projected': got.count, 'linked': [bool(getattr(g, 'isReference', None)) for g in got]}, look()])
    except Exception: steps.append(['tie to the neighbor failed by script', traceback.format_exc()[-300:]])
    d.activateRootComponent(); wait(2); steps.append(['finished in place', look()])
    try: OUT['save said'] = asm.save('after the edit in place')
    except Exception: OUT['save said'] = traceback.format_exc()[-300:]
    wait(25); steps.append(['saved from the assembly', look()])


def close():
    app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType); wait(2)
    for doc in [x for x in app.documents if x.name.startswith(TAG)]: doc.close(False); wait(1)
    OUT['left open'] = [x.name for x in app.documents]


def run(_context):
    mode = open(os.path.join(HERE, 'mode.txt'), encoding='utf-8-sig').read().strip()
    try: {'settings': settings, 'again': again, 'make': make, 'edit': edit, 'close': close}[mode]()
    except Exception: OUT['ERROR'] = traceback.format_exc()
    with open(os.path.join(HERE, 'tl-%s.json' % mode), 'w', encoding='utf-8') as f: json.dump(OUT, f, indent=1, default=str)
    print(json.dumps(OUT, indent=1, default=str))
