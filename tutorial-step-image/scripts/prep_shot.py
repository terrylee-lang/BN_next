"""截圖前處理：裁切、畫紅框、遮蓋。
用法（python 內呼叫）：
  from prep_shot import prep
  prep(src, dst, crop=(x0,y0,x1,y1), boxes=[(x0,y0,x1,y1)], masks=[(x0,y0,x1,y1)], box_color='red')
座標一律用原圖像素；boxes/masks 先畫再裁切。
"""
from PIL import Image, ImageDraw
COLORS={'red':(229,57,53),'orange':(242,120,40)}
def prep(src,dst,crop=None,boxes=(),masks=(),box_color='red',width=None,radius=0,mask_fill=None):
    im=Image.open(src).convert('RGB'); d=ImageDraw.Draw(im)
    w=width or max(6,round(im.size[0]/75))
    for m in masks:
        fill=mask_fill or im.getpixel((min(m[2]+5,im.size[0]-1),m[1]))
        d.rectangle(m,fill=fill)
    c=COLORS.get(box_color,box_color)
    for b in boxes:
        if radius: d.rounded_rectangle(b,radius=radius,outline=c,width=w)
        else: d.rectangle(b,outline=c,width=w)
    if crop: im=im.crop(crop)
    im.save(dst); return im.size
def grid(src,dst,step=100):
    """產生帶座標格線的縮圖，用來判斷裁切與框線座標。"""
    im=Image.open(src).convert('RGB'); s=3 if im.size[0]>1500 else 2
    t=im.resize((im.size[0]//s,im.size[1]//s)); d=ImageDraw.Draw(t)
    for x in range(0,t.size[0],step//s*1):
        d.line([(x,0),(x,10)],fill='red'); d.text((x+2,12),str(x*s),fill='red')
    for y in range(0,t.size[1],step//s*1):
        d.line([(0,y),(10,y)],fill='red'); d.text((12,y),str(y*s),fill='red')
    t.save(dst)
