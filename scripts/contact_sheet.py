import sys,glob
from PIL import Image,ImageDraw
pre=sys.argv[1];out=sys.argv[2]
fs=sorted(glob.glob(pre+'-*.jpg'),key=lambda f:int(f.rsplit('-',1)[1].split('.')[0]))
ims=[Image.open(f) for f in fs];w,h=ims[0].size
cols=10;rows=(len(ims)+cols-1)//cols
S=Image.new('RGB',(cols*(w+3),rows*(h+12)),'white');d=ImageDraw.Draw(S)
for i,im in enumerate(ims):
  x=(i%cols)*(w+3);y=(i//cols)*(h+12);S.paste(im,(x,y+11));d.text((x+1,y),str(i+1),fill='red')
S.save(out,quality=80);print(out,S.size)
