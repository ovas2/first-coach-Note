# 앱의 그림 레이어를 흉내 낸 투명 PNG 3장 (정지 그림 / 자막 / 클립 이름)
from PIL import Image, ImageDraw, ImageFont
import glob
W,H=1280,720
f=[p for p in glob.glob('/usr/share/fonts/**/DejaVuSans-Bold.ttf',recursive=True)]
font=lambda s: ImageFont.truetype(f[0],s) if f else ImageFont.load_default()
# 1) 정지 그림: 화살표 + 링
im=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(im)
d.line([(250,520),(560,330)],fill=(255,59,48,255),width=8)
d.polygon([(560,330),(515,335),(540,372)],fill=(255,59,48,255))
d.ellipse([(640,470),(760,530)],outline=(255,214,10,255),width=7)
im.save('key.png')
# 2) 자막
im=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(im);t='Stick on the ice!';ft=font(40)
w=d.textlength(t,font=ft);d.rounded_rectangle([(W/2-w/2-24,H-110),(W/2+w/2+24,H-50)],12,fill=(0,0,0,170));d.text((W/2-w/2,H-104),t,font=ft,fill='white')
im.save('cap.png')
# 3) 클립 이름
im=Image.new('RGBA',(W,H),(0,0,0,0));d=ImageDraw.Draw(im);t='BO (1)  1P  5v5';ft=font(26)
w=d.textlength(t,font=ft);d.rounded_rectangle([(W-w-48,20),(W-20,64)],8,fill=(0,0,0,150));d.text((W-w-34,25),t,font=ft,fill='white')
im.save('label.png')
print('ok')
