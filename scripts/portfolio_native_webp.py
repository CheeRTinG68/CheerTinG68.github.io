from pathlib import Path
from PIL import Image, ImageOps, ImageCms
from io import BytesIO
import re, json, html

page=Path("index.html")
original=page.read_text(encoding="utf-8")
out=Path("web-images/native")
out.mkdir(parents=True,exist_ok=True)
report={}
def encode(name):
    if name in report: return report[name]["variants"]
    path=Path(name)
    with Image.open(path) as raw:
        im=ImageOps.exif_transpose(raw)
        alpha="A" in im.getbands() or "transparency" in im.info
        profile=im.info.get("icc_profile")
        im=im.convert("RGBA" if alpha else "RGB")
        if profile:
            try:
                a=im.getchannel("A") if alpha else None
                im=ImageCms.profileToProfile(im.convert("RGB"),BytesIO(profile),ImageCms.createProfile("sRGB"),outputMode="RGB")
                if a is not None: im.putalpha(a)
            except Exception: pass
        w,h=im.size
        hero=name.startswith("img01_")
        small=name.startswith(("img03_","img27_"))
        design=bool(re.match(r"img(?:17|18|19|20|21|22|23|24|25|26|28|29|30|31|32|33|34)",name))
        limit=min(w,1920 if hero else 480 if small else 2400 if design else 1920)
        widths=sorted(set(min(limit,x) for x in ([640,1280,limit] if hero else [320,limit] if small else [480,960,limit])))
        variants=[]
        for ww in widths:
            hh=max(1,round(h*ww/w))
            pic=im if (ww,hh)==(w,h) else im.resize((ww,hh),Image.Resampling.LANCZOS)
            dest=out/(path.stem+"-"+str(ww)+".webp")
            pic.save(dest,"WEBP",quality=93 if design else 90 if small else 86,method=5)
            with Image.open(dest) as verify:
                assert verify.size==(ww,hh)
                verify.load()
            variants.append({"width":ww,"file":str(dest),"bytes":dest.stat().st_size})
        report[name]={"original_bytes":path.stat().st_size,"variants":variants}
        return variants
def convert(m):
    tag=m.group()
    match=re.search(r'\bdata-original="([^"]+)"',tag)
    if not match: return tag
    name=match.group(1)
    prev=re.search(r'\bsrc="([^"]+)"',tag).group(1)
    assert prev.startswith("data:image/")
    variants=encode(name)
    hero=name.startswith("img01_")
    small=name.startswith(("img03_","img27_"))
    cover="luocha-cover-image" in tag
    full=hero or name.startswith(("img20_","img28_","img29_","img30_","img34_","img35_"))
    sizes="100vw" if hero else "(max-width: 520px) 200px, 260px" if small else "(max-width: 700px) 94vw, (max-width: 1300px) 92vw, 1200px" if full else "(max-width: 700px) 94vw, (max-width: 1300px) 46vw, 600px"
    srcset=", ".join(v["file"]+" "+str(v["width"])+"w" for v in variants)
    mid=variants[min(1,len(variants)-1)]["file"]
    tag=re.sub(r'\s(?:src|srcset|sizes|data-mobile|data-desktop|loading|decoding|fetchpriority|onerror)="[^"]*"','',tag)
    attrs=f' src="{mid}" srcset="{srcset}" sizes="{sizes}" loading="{"eager" if hero or name.startswith("img03_") else "lazy"}" decoding="async"'
    if hero: attrs+=' fetchpriority="high"'
    attrs+=f' data-fallback="{prev}" onerror="this.onerror=null;this.removeAttribute(\'srcset\');this.src=this.dataset.fallback;"'
    return tag[:-1]+attrs+">"
text=re.sub(r'<img\b[^>]*>',convert,original)
# Local film cover: reuse existing official artwork, no external image dependency.
text=re.sub(r'<img class="jinling-cover"[^>]*>', '<img class="jinling-cover poster-fallback" src="jinling-poster.webp" alt="《金陵来信》正式电影海报" width="720" height="960" loading="lazy" decoding="async">',text,count=1)
text=text.replace('content="editorial-film-20261214"','content="native-webp-20261214"')
# Remove redundant animation and network fetch/abort logic; leave player click behavior.
start=text.index('// ── 鼠标光晕跟随 ──')
stop=text.index('</script>',start)
text=text[:start]+'''// Native responsive images; embedded previews remain available on load failure.
document.querySelectorAll('.film-play').forEach(button=>button.addEventListener('click',()=>{
  const frame=document.createElement('iframe');
  frame.title=button.dataset.title || 'Film';
  frame.src=button.dataset.video;
  frame.style.cssText='position:absolute;inset:0;width:100%;height:100%;border:0;';
  frame.allowFullscreen=true;
  frame.allow='autoplay; fullscreen; picture-in-picture';
  button.replaceWith(frame);
}));
'''+text[stop:]
text=re.sub(r'<!-- LOADING SCREEN -->[\s\S]*?<!-- NAV -->','<!-- NAV -->',text,count=1)
css='''
<style>
/* Quiet, content-first presentation. */
nav{transform:none;animation:none;}
#hero .img-nat{animation:none;}
.reveal,.reveal-left,.reveal-right,.stagger>*{opacity:1!important;transform:none!important;animation:none!important;transition:none!important;}
.img-nat img,.footer-hero .img-nat img{transform:none!important;filter:none!important;transition:none!important;}
.img-nat:hover img,.footer-hero .img-nat:hover img{transform:none!important;filter:none!important;}
.jinling-play{background:#13110f!important;}
.jinling-cover.poster-fallback{object-fit:contain;background:#13110f;}
.footer-hero{max-width:1200px;margin:0 auto;}
.footer-bar{max-width:1296px;margin:auto;}
@media(max-width:520px){.featured-film-inner{align-items:center;}.film-poster-editorial{width:min(100%,340px);}}
</style>
'''
text=text.replace("</head>",css+"</head>",1)
assert len(re.findall(r'<img\b',text))==len(re.findall(r'<img\b',original))
assert len(re.findall(r'data-fallback="data:image/',text))==len(re.findall(r'data-original="',original))
assert not re.search(r'<img\b[^>]*\bsrc="https?://',text)
assert "fetch(chosen.url" not in text and "button.replaceWith(frame)" in text
assert all(x in text for x in ["BV1vSCoz7EfD","BV14jDuBcEA5",'id="jinling"','id="vi"','id="photo"','当前为此前发布版本'])
for tag in re.findall(r'<img\b[^>]*>',text):
    src=re.search(r'\bsrc="([^"]+)"',tag).group(1)
    assert src.endswith(".webp") and Path(src).is_file(),src
    m=re.search(r'\bsrcset="([^"]+)"',tag)
    if m:
        for ref in m.group(1).split(","):
            assert Path(ref.strip().split()[0]).is_file(),ref
page.write_text(text,encoding="utf-8")
summary={"unique_originals":len(report),"image_elements":len(re.findall(r'<img\b',text)),"variants":sum(len(x["variants"]) for x in report.values()),"original_bytes":sum(x["original_bytes"] for x in report.values()),"largest_variant_bytes":sum(x["variants"][-1]["bytes"] for x in report.values()),"middle_variant_bytes":sum(x["variants"][min(1,len(x["variants"])-1)]["bytes"] for x in report.values()),"images":report}
(out/"report.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in summary.items() if k!="images"},ensure_ascii=False))
