"""The shaded picture of a shaded-with-edges view (ADR-074).

A picture is {'w', 'h', 'rgb', 'alpha', 'extent'}: w x h pixels, top row first, 8-bit RGB and 8-bit alpha
(0 = paper, no model there), and the model-mm box it covers in the view plane, [u0, u1, v0, v1]. The PDF draws it
as an image, the screen as a PNG, the drawing file keeps it as a base64 PNG.
"""
import base64
import struct
import zlib

# Shading colour: a light blue-grey, so black edges stay easy to read on top of it.
BASE = (0.80, 0.85, 0.92)
# The darkest a face turned away from the light gets, as a share of the base colour.
FLOOR = 0.55


def tone_to_rgb(value):
    """(r, g, b) bytes for a light value 0..1."""
    k = FLOOR + (1.0 - FLOOR) * max(0.0, min(1.0, float(value)))
    return tuple(int(round(255 * c * k)) for c in BASE)


def png_bytes(pic):
    """The picture as RGBA PNG file bytes."""
    w, h, rgb, alpha = pic['w'], pic['h'], pic['rgb'], pic.get('alpha')
    if alpha is None:
        alpha = b'\xff' * (w * h)
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        line = bytearray(4 * w)
        line[0::4] = rgb[3 * w * y:3 * w * (y + 1):3]
        line[1::4] = rgb[3 * w * y + 1:3 * w * (y + 1):3]
        line[2::4] = rgb[3 * w * y + 2:3 * w * (y + 1):3]
        line[3::4] = alpha[w * y:w * (y + 1)]
        rows += line

    def chunk(tag, data):
        body = tag + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)

    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(bytes(rows), 9)) + chunk(b'IEND', b''))


def png_base64(pic):
    """Base64 PNG text, kept on the picture under '_png' (keys starting with _ are not saved twice)."""
    text = pic.get('_png')
    if text is None:
        text = base64.b64encode(png_bytes(pic)).decode('ascii')
        pic['_png'] = text
    return text


def data_uri(pic):
    return 'data:image/png;base64,' + png_base64(pic)


def to_record(pic):
    """What the drawing file keeps: {'png': base64 text, 'extent': [u0, u1, v0, v1]}."""
    return {'png': png_base64(pic), 'extent': [float(v) for v in pic['extent']]}


def from_record(record):
    """The picture back from the drawing file's record, or None for no record."""
    if not record or not record.get('png'):
        return None
    w, h, rgb, alpha = _decode(base64.b64decode(record['png']))
    return {'w': w, 'h': h, 'rgb': rgb, 'alpha': alpha if alpha is not None else b'\xff' * (w * h),
            'extent': tuple(float(v) for v in record['extent']), '_png': record['png']}


def _decode(blob):
    """(w, h, rgb, alpha). The RGBA, no-filter PNG png_bytes writes is unpacked by slices; any other PNG goes
    through the logo reader."""
    w, h, bit, color = struct.unpack('>IIBB', blob[16:26])
    if bit == 8 and color == 6 and blob[12:16] == b'IHDR':
        pos, idat = 8, []
        while pos + 8 <= len(blob):
            length = struct.unpack('>I', blob[pos:pos + 4])[0]
            tag = blob[pos + 4:pos + 8]
            if tag == b'IDAT':
                idat.append(blob[pos + 8:pos + 8 + length])
            pos += 12 + length
        raw = zlib.decompress(b''.join(idat))
        stride = 4 * w + 1
        if all(raw[y * stride] == 0 for y in range(h)):
            px = b''.join(raw[y * stride + 1:(y + 1) * stride] for y in range(h))
            rgb = bytearray(3 * w * h)
            rgb[0::3], rgb[1::3], rgb[2::3] = px[0::4], px[1::4], px[2::4]
            return w, h, bytes(rgb), bytes(px[3::4])
    from .logodraw import _decode_png
    return _decode_png(blob)


def frame_box(pic, frame, extent, scale, moved=(0.0, 0.0)):
    """(x, y, w, h) on the sheet for the picture of a view drawn in `frame` (the view element) at `scale`,
    whose lines span `extent`: the same placement the view's lines get. moved: how far a break brings it (model mm)."""
    x, y, w, h = float(frame['x']), float(frame['y']), float(frame['w']), float(frame['h'])
    u0, u1, v0, v1 = extent
    pu0, pu1 = (c + moved[0] for c in pic['extent'][:2])
    pv0, pv1 = (c + moved[1] for c in pic['extent'][2:])
    s = float(scale or 1.0)
    cx, cy = x + w / 2.0, y + h / 2.0
    uc, vc = (u0 + u1) / 2.0, (v0 + v1) / 2.0
    return cx + (pu0 - uc) * s, cy + (pv0 - vc) * s, (pu1 - pu0) * s, (pv1 - pv0) * s


def _pixels(pic):
    if 'rgb' in pic:
        return pic['w'], pic['h'], pic['rgb'], pic.get('alpha') or b'\xff' * (pic['w'] * pic['h'])
    return _decode(base64.b64decode(pic['_png']))


def trimmed(pic, box):
    """The part of a picture inside box (u0, u1, v0, v1), model mm; None when nothing of it is."""
    w, h, rgb, alpha = _pixels(pic)
    u0, u1, v0, v1 = pic['extent']
    du, dv = (u1 - u0) / w, (v1 - v0) / h
    c0, c1 = max(0, round((max(box[0], u0) - u0) / du)), min(w, round((min(box[1], u1) - u0) / du))
    r0, r1 = max(0, round((v1 - min(box[3], v1)) / dv)), min(h, round((v1 - max(box[2], v0)) / dv))
    if c0 >= c1 or r0 >= r1:
        return None
    return {'w': c1 - c0, 'h': r1 - r0, 'rgb': b''.join(rgb[3 * (w * r + c0):3 * (w * r + c1)] for r in range(r0, r1)),
            'alpha': b''.join(alpha[w * r + c0:w * r + c1] for r in range(r0, r1)),
            'extent': (u0 + c0 * du, u0 + c1 * du, v1 - r1 * dv, v1 - r0 * dv)}


def cropped(pic, clip):
    """A picture with everything outside a boundary (sheet2d.detail) clear, no larger than the boundary; None when nothing is left."""
    if clip['boundary'] == 'circle':
        (cu, cv), r = clip['center'], clip['r']
        pts = [(cu - r, cv - r), (cu + r, cv + r)]
    else:
        pts = clip['points']
    us, vs = zip(*pts)
    out = trimmed(pic, (min(us), max(us), min(vs), max(vs)))
    if out is None:
        return None
    w, h, (u0, u1, v0, v1) = out['w'], out['h'], out['extent']
    alpha = bytearray(w * h)
    for row in range(h):
        v = v1 - (row + 0.5) * (v1 - v0) / h
        if clip['boundary'] == 'circle':
            half = r * r - (v - cv) ** 2
            hits = [cu - half ** 0.5, cu + half ** 0.5] if half > 0 else []
        else:
            hits = sorted(a[0] + (v - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                          for a, b in zip(pts, list(pts[1:]) + [pts[0]]) if (a[1] > v) != (b[1] > v))
        for a, b in zip(hits[::2], hits[1::2]):
            c0, c1 = (min(w, max(0, round((x - u0) * w / (u1 - u0)))) for x in (a, b))
            alpha[row * w + c0:row * w + c1] = out['alpha'][row * w + c0:row * w + c1]
    out['alpha'] = bytes(alpha)
    return out
