"""Package an offline GAME-02 build from the audited MODEL-02 catalog."""
import argparse
import base64
from collections import Counter
import json
from pathlib import Path
import shutil
from PIL import Image
from tools.build_catalog import CLASSES
from tools.build_models import file_sha256

ROOT=Path(__file__).resolve().parents[1]
APP_FILES=("index.html","cell-raster.js","cell-types.js","cell-camera.js")

def package(catalog_dir, output, root=ROOT):
    source=Path(catalog_dir).resolve()
    output=Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError("output must be empty")
    data=json.loads((source/"catalog.json").read_text(encoding="utf-8"))
    if data["schema"]!=1 or data["kind"]!="cell-raster-catalog":
        raise ValueError("unknown source catalog")
    records=[]
    seen_ids,seen_hashes=set(),set()
    for s in data["samples"]:
        cell=s["cell_type"]
        if cell not in CLASSES or s["annotation"]["label"].strip().lower()!=cell:
            raise ValueError("class mismatch")
        if s["id"] in seen_ids or s["sprite_sha256"] in seen_hashes:
            raise ValueError("duplicate specimen")
        if s["qa"]["status"]!="technical_pass" or s["qa"]["pixel_mismatches"]!=0:
            raise ValueError("specimen not accepted")
        for key in ("photo","mask","sprite"):
            path=(source/s[key]).resolve()
            if not path.is_relative_to(source) or not path.is_file() or file_sha256(path)!=s[key+"_sha256"]:
                raise ValueError("source file hash or path mismatch: "+key)
        path=source/s["sprite"]
        with Image.open(path) as im:
            if im.format!="PNG" or im.mode!="RGBA" or list(im.size)!=s["sprite_size_px"]:
                raise ValueError("sprite format or size mismatch")
            width,height=im.size
        records.append({"id":s["id"],"cellType":cell,"width":width,"height":height,
            "sha256":s["sprite_sha256"],"photoSha256":s["photo_sha256"],"maskSha256":s["mask_sha256"],
            "nucleusFraction":s["nucleus_area_fraction"],"sourcePhoto":s["photo"],
            "dataUrl":"data:image/png;base64,"+base64.b64encode(path.read_bytes()).decode("ascii")})
        seen_ids.add(s["id"])
        seen_hashes.add(s["sprite_sha256"])
    counts=Counter(s["cellType"] for s in records)
    if set(counts)!=set(CLASSES) or len(set(counts.values()))!=1 or not 1<=next(iter(counts.values()))<=100:
        raise ValueError("balanced complete catalog required")
    output.mkdir(parents=True,exist_ok=True)
    for name in APP_FILES:
        shutil.copyfile(root/name,output/name)
    payload={"schema":1,"samples":records,"sources":data["sources"],"sourceCatalogSha256":file_sha256(source/"catalog.json"),"expertReview":"pending"}
    (output/"cell-catalog-data.js").write_text("globalThis.CELL_CATALOG = "+json.dumps(payload,ensure_ascii=True,separators=(",",":"))+";\n",encoding="utf-8")
    shutil.copyfile(source/"ATTRIBUTION.txt",output/"ATTRIBUTION.txt")
    shutil.copyfile(source/"catalog.json",output/"SOURCE_CATALOG.json")
    (output/"README.txt").write_text("CELL GAME-02: extract all files to one directory and open index.html in Chromium or another modern browser. No server, internet or installation required. 5 classes; neutrophil phagocytosis, eosinophil surface degranulation and basophil histamine/permeability observation; monocyte migration/differentiation and macrophage cleanup; lymphocyte B, CD8 T and NK educational roles. Generic lymphocyte photographs are not subtype-identified. Camera Auto follows the cell on narrow screens; select overview to navigate the whole field. SOURCE_CATALOG.json refers to the full MODEL-02 data artifact; source photos and masks are not duplicated in this game bundle. Expert morphology review pending. See ATTRIBUTION.txt.\n",encoding="utf-8")
    return {"count":len(records),"classes":dict(counts),"data_bytes":(output/"cell-catalog-data.js").stat().st_size,"source_catalog_sha256":payload["sourceCatalogSha256"]}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("catalog")
    p.add_argument("output")
    a=p.parse_args()
    print(json.dumps(package(a.catalog,a.output),ensure_ascii=False))
