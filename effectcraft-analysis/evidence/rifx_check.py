#!/usr/bin/env python3
"""Independent check of EffectCraft's .aep container claims.

Written for this analysis. It shares no code with EffectCraft or craft-aep. It parses an
.aep as RIFX, re-serialises the tree, and compares the result with the input byte for byte.
It then reports the chunk facts that docs/aep-format.md states, so they can be compared.

Usage: python3 rifx_check.py file.aep [file.aep ...]
"""
import collections
import struct
import sys

NESTED_IDS = {b"tdsn", b"pdnm", b"fnam"}
MAX_DEPTH = 64


class Bad(Exception):
    pass


def parse_seq(buf, start, end, depth):
    """Parse a chunk sequence in buf[start:end]. Returns a list of nodes."""
    out = []
    pos = start
    while pos < end:
        if end - pos < 8:
            raise Bad(f"{end - pos} stray bytes at {pos}")
        cid = buf[pos:pos + 4]
        (size,) = struct.unpack(">I", buf[pos + 4:pos + 8])
        body_start = pos + 8
        body_end = body_start + size
        if body_end > end:
            raise Bad(f"chunk {cid!r} at {pos} declares {size}, {end - body_start} remain")
        pad = None
        nxt = body_end
        if size % 2 == 1 and body_end < end:
            pad = buf[body_end]
            nxt = body_end + 1
        node = {"id": cid, "offset": pos, "size": size, "pad": pad}
        if cid == b"LIST":
            if size < 4:
                raise Bad(f"LIST at {pos} shorter than its type")
            node["list_type"] = buf[body_start:body_start + 4]
            try:
                if depth + 1 > MAX_DEPTH:
                    raise Bad("too deep")
                node["children"] = parse_seq(buf, body_start + 4, body_end, depth + 1)
            except Bad:
                node["opaque"] = buf[body_start + 4:body_end]
        elif cid in NESTED_IDS:
            try:
                node["children"] = parse_seq(buf, body_start, body_end, depth + 1)
            except Bad:
                node["data"] = buf[body_start:body_end]
        else:
            node["data"] = buf[body_start:body_end]
        out.append(node)
        pos = nxt
    return out


def write_seq(nodes):
    out = bytearray()
    for i, n in enumerate(nodes):
        if n["id"] == b"LIST":
            inner = n["opaque"] if "opaque" in n else write_seq(n["children"])
            body = n["list_type"] + inner
        elif "children" in n:
            body = write_seq(n["children"])
        else:
            body = n["data"]
        out += n["id"] + struct.pack(">I", len(body)) + body
        if len(body) % 2 == 1:
            last = i == len(nodes) - 1
            if n["pad"] is not None:
                out.append(n["pad"])
            elif not last:
                out.append(0)
    return bytes(out)


def walk(nodes, path=()):
    for n in nodes:
        name = n["id"].decode("latin-1")
        if n["id"] == b"LIST":
            name = "LIST:" + n["list_type"].decode("latin-1")
        here = path + (name,)
        yield here, n
        if "children" in n:
            yield from walk(n["children"], here)


def text(b):
    return b.split(b"\x00")[0].decode("latin-1")


def check(path):
    buf = open(path, "rb").read()
    print(f"== {path}")
    print(f"   file bytes            : {len(buf)}")
    if buf[:4] != b"RIFX":
        print("   NOT RIFX")
        return False
    (declared,) = struct.unpack(">I", buf[4:8])
    form = buf[8:12]
    end = 8 + declared
    trailer = buf[end:]
    print(f"   magic / form type     : {buf[:4]!r} / {form!r}")
    print(f"   declared size         : {declared} (container ends at byte {end})")
    print(f"   bytes after container : {len(trailer)}"
          + (f", starts {trailer[:24]!r}" if trailer else ""))
    tree = parse_seq(buf, 12, end, 1)
    rebuilt = b"RIFX" + struct.pack(">I", declared) + form + write_seq(tree) + trailer
    same = rebuilt == buf
    print(f"   re-serialised == input: {same}")

    nodes = list(walk(tree))
    ids = collections.Counter(p[-1] for p, _ in nodes)
    depth = max(len(p) for p, _ in nodes)
    opaque = collections.Counter(p[-1] for p, n in nodes if "opaque" in n)
    odd = sum(1 for _, n in nodes if n["size"] % 2 == 1)
    print(f"   chunks / distinct ids : {len(nodes)} / {len(ids)}")
    print(f"   deepest nesting       : {depth}")
    print(f"   odd-sized bodies      : {odd}")
    print(f"   opaque LISTs          : {dict(opaque) or 'none'}")

    def sizes(cid):
        return sorted({n['size'] for p, n in nodes if p[-1] == cid})

    for cid, claim in (("ldta", 164), ("cdta", 204), ("idta", None), ("tdb4", None),
                       ("tdmn", 40), ("head", None), ("svap", None)):
        got = sizes(cid)
        note = "" if claim is None else f"   (doc claims {claim}: {'match' if got == [claim] else 'DIFFERS'})"
        print(f"   size of {cid!r:7}       : {got or 'absent'}{note}")

    print(f"   LIST:Item / LIST:Layr : {ids.get('LIST:Item', 0)} / {ids.get('LIST:Layr', 0)}")
    nested = {k: ids[k] for k in ("tdsn", "pdnm", "fnam") if k in ids}
    kids = collections.Counter(
        tuple(c["id"].decode("latin-1") for c in n.get("children", []))
        for p, n in nodes if p[-1] in ("tdsn", "pdnm", "fnam"))
    print(f"   nested non-LIST ids   : {nested}; child ids seen: {dict(kids)}")

    fx = collections.Counter()
    for p, n in nodes:
        if p[-1] == "tdmn" and "LIST:sspc" in p:
            fx[text(n["data"])] += 1
    top_fx = [k for k in fx if not k.startswith("ADBE Effect Built In")]
    print(f"   match names under sspc: {len(fx)} distinct")
    print(f"   LIST:sspc (effects)   : {ids.get('LIST:sspc', 0)}")
    exprs = ids.get("LIST:tdbs", 0)
    print(f"   LIST:tdbs (properties): {exprs}")
    print(f"   Utf8 chunks           : {ids.get('Utf8', 0)}")
    return same


if __name__ == "__main__":
    ok = all([check(p) for p in sys.argv[1:]])
    sys.exit(0 if ok else 1)
