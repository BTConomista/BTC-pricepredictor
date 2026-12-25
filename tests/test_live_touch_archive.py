import gzip
import json
import sys
import zlib
from pathlib import Path
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import live_touch as LT
import live_touch_archive as A
import live_touch_coverage as C
from test_live_touch_coverage import forecast, outcome

DAY = "2026-12-26"

def raw():
    return LT.json_bytes(forecast())

def test_deterministic_exact_pack():
    b=raw()
    a,m=A.pack(b,DAY)
    assert (a,m)==A.pack(b,DAY)
    assert A.unpack(a,m,DAY)==b
    assert json.loads(m)["original_sha256"]==LT.digest(b)

def test_mixed_legacy_compressed_identity_and_dedup(tmp_path):
    p=tmp_path/"source"
    p.mkdir()
    f=p/(DAY+".json")
    f.write_bytes(raw())
    archive=tmp_path/"archive"
    A.pack_file(f,archive)
    legacy=archive/"forecasts"/LT.VERSION/(DAY+".json")
    legacy.write_bytes(raw())
    # Another date, stored only in plain format.
    obj=forecast()
    start=LT.utc_time("2026-12-27T00:00:00Z")
    obj["window_start_utc_inclusive"]=LT.iso(start)
    obj["forecast_id"]=LT.digest(f"{LT.VERSION}|BTC/USD|{LT.iso(start)}".encode())
    (legacy.parent/"2026-12-27.json").write_bytes(LT.json_bytes(obj))
    dest=tmp_path/"restore"
    A.restore(archive,dest)
    assert len(list((dest/"forecasts"/LT.VERSION).iterdir()))==2
    assert (dest/"forecasts"/LT.VERSION/legacy.name).read_bytes()==raw()
    with pytest.raises(ValueError): A.restore(archive,dest)
    # Conflict even though both valid identities.
    different=forecast();different["source"]={"different":True}
    legacy.write_bytes(LT.json_bytes(different))
    with pytest.raises(ValueError): A.restore(archive,tmp_path/"conflict")
    assert not (tmp_path/"conflict").exists()

def test_missing_or_orphan_manifest(tmp_path):
    f=tmp_path/(DAY+".json")
    f.write_bytes(raw())
    root=tmp_path/"archive";A.pack_file(f,root)
    manifest=root/"archive-manifests"/LT.VERSION/(DAY+".json")
    bytes_=manifest.read_bytes()
    manifest.unlink()
    with pytest.raises(ValueError): list(A.inspect(root))
    manifest.write_bytes(bytes_)
    (root/"forecasts"/LT.VERSION/(DAY+".json.gz")).unlink()
    with pytest.raises(ValueError): list(A.inspect(root))

def test_wrong_day_corruption_noncanonical():
    a,m=A.pack(raw(),DAY)
    for wrong in (a[:-1],a[:20]+b"x"+a[21:]):
        with pytest.raises(ValueError): A.unpack(wrong,m,DAY)
    for wrong in ("2026-12-27","../2026-12-26","2026-02-31"):
        with pytest.raises(ValueError): A.unpack(a,m,wrong)
    with pytest.raises(ValueError): A.pack(raw()+b" ",DAY)
    obj=json.loads(m);obj["original_sha256"]="0"*64
    with pytest.raises(ValueError): A.unpack(a,LT.json_bytes(obj),DAY)

def test_inflate_cap_trailing_and_truncated_even_with_updated_gzip_hash():
    a,m=A.pack(raw(),DAY)
    for invalid in (gzip.compress(b"x"*(A.MAX_JSON+1),mtime=0),a+a,a[:-1]):
        obj=json.loads(m);obj["gzip_sha256"]=LT.digest(invalid);obj["gzip_bytes"]=len(invalid)
        with pytest.raises((ValueError,zlib.error)): A.unpack(invalid,LT.json_bytes(obj),DAY)

def test_score_identity_and_coverage_unchanged():
    f=forecast();o=outcome(f)
    a,m=A.pack(raw(),DAY)
    restored=json.loads(A.unpack(a,m,DAY))
    assert LT.digest(LT.json_bytes(restored))==o["forecast_sha256"]
    t=LT.utc_time("2026-12-27T02:00:00Z")
    assert C.reconcile([f],[o],t)==C.reconcile([restored],[o],t)

def test_reject_symlink_and_unexpected_file(tmp_path):
    folder=tmp_path/"forecasts"/LT.VERSION
    folder.mkdir(parents=True)
    f=folder/(DAY+".json");other=tmp_path/"other";other.write_bytes(raw())
    f.symlink_to(other)
    with pytest.raises(ValueError): list(A.inspect(tmp_path))
    f.unlink();(folder/"unexpected.txt").write_bytes(raw())
    with pytest.raises(ValueError): list(A.inspect(tmp_path))
