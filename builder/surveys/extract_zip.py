"""Safe listing / extraction of survey zips (untrusted) into a fresh directory.
    python -I extract_zip.py list <zip>
    python -I extract_zip.py extract <zip> <destdir> [pattern ...]   (patterns: case-insensitive substrings of member names)
Members with absolute paths or '..' are refused; nested zips are not opened automatically."""
import os, sys, zipfile

def safe_members(z):
    for m in z.infolist():
        n = m.filename.replace("\\", "/")
        if n.startswith("/") or ".." in n.split("/") or ":" in n:
            print("REFUSED", n); continue
        yield m

def main():
    cmd, zp = sys.argv[1], sys.argv[2]
    with zipfile.ZipFile(zp) as z:
        if cmd == "list":
            for m in z.infolist():
                print(f"{m.file_size:>12} {m.filename}")
            return
        dest = sys.argv[3]
        pats = [p.lower() for p in sys.argv[4:]]
        os.makedirs(dest, exist_ok=True)
        for m in safe_members(z):
            if m.is_dir(): continue
            if pats and not any(p in m.filename.lower() for p in pats): continue
            out = os.path.join(dest, *m.filename.replace("\\", "/").split("/"))
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with z.open(m) as src, open(out, "wb") as dst:
                while True:
                    b = src.read(1 << 20)
                    if not b: break
                    dst.write(b)
            print("x", m.filename)

if __name__ == "__main__":
    main()
