"""IRS TEOS access: stream the index, range-extract individual returns.

Individual XML returns are pulled out of batch zips with HTTP range
requests, so monthly updates never download hundreds of MB per batch.
Some IRS batch zips use Deflate64 (method 9); handled via inflate64.
"""
import csv
import io
import struct
import urllib.request
import zipfile
import zlib
from collections import defaultdict

INDEX_URL = "https://apps.irs.gov/pub/epostcard/990/xml/{year}/index_{year}.csv"
BATCH_URL = "https://apps.irs.gov/pub/epostcard/990/xml/{year}/{batch}.zip"

class RangeFile(io.RawIOBase):
    """Seekable read-only file over HTTP range requests."""
    def __init__(self, url):
        self.url, self.pos = url, 0
        req = urllib.request.Request(url, method="HEAD")
        with urllib.request.urlopen(req, timeout=30) as r:
            self.size = int(r.headers["Content-Length"])
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.size + off if whence == 2 else self.pos + off
        return self.pos
    def read(self, n=-1):
        if n < 0: n = self.size - self.pos
        if n <= 0: return b""
        req = urllib.request.Request(
            self.url, headers={"Range": f"bytes={self.pos}-{self.pos + n - 1}"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
        self.pos += len(data)
        return data

def stream_index(year=2025, return_type="990PF", limit=100):
    """Yield index rows for one return type without downloading the index."""
    url = INDEX_URL.format(year=year)
    with urllib.request.urlopen(url, timeout=30) as r:
        reader = csv.DictReader(io.TextIOWrapper(r, encoding="utf-8", errors="replace"))
        found = 0
        for row in reader:
            if row.get("RETURN_TYPE") == return_type:
                yield row
                found += 1
                if found >= limit:
                    return

def _extract(zf, name):
    try:
        return zf.read(name)
    except NotImplementedError:
        info = zf.getinfo(name)
        rf = zf.fp
        rf.seek(info.header_offset)
        hdr = rf.read(30)
        (_, _, _, method, _, _, _, _, _, nlen, elen) = struct.unpack("<IHHHHHIIIHH", hdr)
        rf.read(nlen + elen)
        comp = rf.read(info.compress_size)
        if method == 9:  # Deflate64
            import inflate64
            return inflate64.Inflater().inflate(comp)
        return zlib.decompress(comp, -15)

def fetch_returns(rows, year=2025):
    """Yield (index_row, raw_xml_bytes) for the given index rows."""
    by_batch = defaultdict(list)
    for row in rows:
        by_batch[row["XML_BATCH_ID"]].append(row)
    for batch, brows in by_batch.items():
        zf = zipfile.ZipFile(RangeFile(BATCH_URL.format(year=year, batch=batch)))
        names = zf.namelist()
        for row in brows:
            match = [n for n in names if row["OBJECT_ID"] in n]
            if match:
                yield row, _extract(zf, match[0])
