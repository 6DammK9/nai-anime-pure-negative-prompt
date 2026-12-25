import struct, os, zlib
base = r"C:\Users\user\.hermes\workspace-261221\temp-astolfo\enhanced"
def png_info(path):
    with open(path,'rb') as f:
        head=f.read(24)
        w,h=struct.unpack('>II', head[16:24])
        f.seek(8)
        out={}
        while True:
            hdr=f.read(8)
            if len(hdr)<8: break
            ln,typ=struct.unpack('>I4s',hdr); data=f.read(ln); f.read(4)
            if typ==b'tEXt':
                k,v=data.split(b'\x00',1); out[k.decode()]=v.decode('utf-8','replace')
            elif typ==b'IEND': break
    return w,h,out
for name in sorted(os.listdir(base)):
    if not name.endswith(".png"): continue
    p=os.path.join(base,name)
    w,h,t=png_info(p)
    lines=t.get("parameters","").split("\n")
    neg=[l for l in lines if l.startswith("Negative prompt")]
    seed=[l for l in lines if "Seed:" in l]
    hires=[l for l in lines if "Hires upscale" in l]
    print(name, f"{w}x{h}", os.path.getsize(p), "|", neg[0][:22] if neg else "NEG-MISSING",
          "|", (seed[0].split("Seed:")[1].split(",")[0] if seed else "SEED-MISSING"),
          "| hires:", (hires[0].split("Hires upscale:")[1].split(",")[0] if hires else "none"))
