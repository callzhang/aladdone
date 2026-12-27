import random
from PIL import Image, ImageDraw
from delta import changed, pack, unpack
def test_unchanged(): im=Image.new("RGB",(1280,720)); assert changed(im,im.copy())==[]
def test_moved_target_maps_back():
    rng=random.Random(3)
    for _ in range(200):
        a=Image.new("RGB",(1280,720),"#2b87d1"); b=a.copy(); p=[(rng.randint(50,1229),rng.randint(50,669)) for _ in range(2)]
        for im,(x,y) in zip((a,b),p): ImageDraw.Draw(im).ellipse([x-50,y-50,x+50,y+50],fill="#d22")
        bx=changed(a,b); pic,pl=pack(b,bx); x,y=p[1]
        back=[(px,py) for top,(l,t,r,bt) in pl if l<=x<r and t<=y<bt for px,py in [unpack(x-l,top+y-t,pl)]]
        assert back and back[0]==(x,y)                                   # round trip
        l,t,r,bt=next(b_ for b_ in bx if b_[0]<=x<b_[2] and b_[1]<=y<b_[3]); assert l<=max(0,x-50) and t<=max(0,y-50) and r>=min(1280,x+50) and bt>=min(720,y+50)   # target not cut
def test_gutter_is_rejected():
    im=Image.new("RGB",(1280,720)); _,pl=pack(im,[(0,0,96,96),(600,300,696,396)]); assert unpack(10,110,pl) is None and unpack(10,130,pl)==(610,302)
