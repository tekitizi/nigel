# Extract the largest raster image on a given PDF page.
import subprocess, sys, os, glob, tempfile
from PIL import Image
pdf, page, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
d = tempfile.mkdtemp()
subprocess.run(['pdfimages','-all','-f',str(page),'-l',str(page),pdf,d+'/i'],check=True,stderr=subprocess.DEVNULL)
best=None
for f in glob.glob(d+'/i-*'):
    try:
        im=Image.open(f)
        if im.mode in ('1','L','LA') and 'smask' in f: continue
        a=im.size[0]*im.size[1]
        if im.mode=='L': a*=0.5
        if not best or a>best[0]: best=(a,f)
    except Exception: pass
im=Image.open(best[1])
if im.mode=='CMYK':
    from PIL import ImageChops
    im=im.convert('RGB')
im=im.convert('RGB')
im.save(out,quality=92)
print(out, im.size)
