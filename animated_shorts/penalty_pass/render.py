"""Render an original narrated reconstruction using projected 3D sets and 2D rigs."""
from dataclasses import dataclass
from pathlib import Path
import argparse
import math
import os
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import ConvexHull

SCALE = float(os.getenv("PASS_RENDER_SCALE","1"))
if SCALE not in (1.,1.5,2.):
    raise ValueError("PASS_RENDER_SCALE must be 1, 1.5, or 2")
W, H, FPS, DURATION = round(480*SCALE), round(854*SCALE), 30, 40
BG_W,BG_H=480,854
HERE = Path(__file__).resolve().parent
FONT = Path("C:/Windows/Fonts")
INK = "#292940"
cv2.setNumThreads(1)

SHOTS = (
    (0, 2.1, "boot"),
    (2.1, 3.6, "hook_face"),
    (3.6, 7.4, "establish"),
    (7.4, 9.5, "keeper"),
    (9.5, 11.4, "keeper_feet"),
    (11.4, 13.75, "waiting"),
    (13.75, 15.3, "the_line"),
    (15.3, 17.9, "tap"),
    (17.9, 19.2, "rolling_ball"),
    (19.2, 21.48, "chase"),
    (21.48, 23.2, "keeper_rush"),
    (23.2, 25.8, "return"),
    (25.8, 27.2, "arrival"),
    (27.2, 28.94, "finish"),
    (28.94, 29.7, "goalcam"),
    (29.7, 31.2, "keeper_after"),
    (31.2, 36.0, "explain"),
    (36.0, 40, "celebrate"),
)

def mix(a, b, t):
    return a + (b - a) * t

def transition(t, start, end):
    return max(0., min(1., (t - start) / (end - start)))

def smooth(t):
    return t * t * (3 - 2 * t)

def ease(t, start, end):
    return smooth(transition(t, start, end))

def track(t, keys):
    for (left, a), (right, b) in zip(keys, keys[1:]):
        if t <= right:
            return mix(np.asarray(a), np.asarray(b), ease(t, left, right))
    return np.asarray(keys[-1][1])

@dataclass
class Camera:
    eye: tuple
    target: tuple
    focal: float

    def __post_init__(self):
        self.origin = np.asarray(self.eye, dtype=float)
        direction = np.asarray(self.target, dtype=float) - self.origin
        self.forward = direction / np.linalg.norm(direction)
        self.right = np.cross((0, 1, 0), self.forward)
        self.right /= np.linalg.norm(self.right)
        self.up = np.cross(self.forward, self.right)
        self.rotation = np.array([self.right,self.up,self.forward]).T

    def project(self, vertices):
        pts = (np.asarray(vertices, dtype=float) - self.origin) @ self.rotation
        with np.errstate(divide="ignore", invalid="ignore"):
            xy = pts[:, :2] / pts[:, 2:3] * (self.focal, -self.focal) + (W/2,H*.49)
        return xy, pts[:, 2]

def look(shot, u):
    cameras = {
        "boot": ((1.84,.35,2.48),(1.63,.35,2.91),(.04,.31,3.91),(.66,.30,4.37),510),
        "hook_face": ((1.61,1.57,11.85),(.71,1.54,12.57),(.04,1.38,14.62),(.08,1.41,14.66),560),
        "establish": ((-7.35,2.85,-4.2),(-3.8,2.15,-1.35),(0,.85,6.2),(0,.86,7.1),525),
        "keeper": ((1.51,1.57,11.62),(.61,1.42,12.55),(0,1.23,14.61),(0,1.14,14.58),550),
        "keeper_feet": ((1.92,.49,13.02),(.71,.37,13.12),(.03,.24,14.75),(.13,.23,14.78),515),
        "waiting": ((10.40,1.85,-7.0),(8.60,1.64,-5.78),(6.2,.96,-3.52),(6.24,1.06,-3.40),555),
        "the_line": ((7.60,.36,-2.08),(7.40,.34,-1.68),(6.25,.30,-3.30),(6.18,.27,-3.40),480),
        "tap": ((-2.24,.73,2.48),(-1.22,.62,2.92),(.23,.57,4.48),(1.69,.36,4.83),500),
        "rolling_ball": ((4.10,.27,3.51),(5.60,.37,4.43),(2.21,.16,4.94),(3.65,.27,5.60),470),
        "chase": ((8.51,1.58,4.28),(6.97,1.53,7.82),(3.96,.74,5.94),(3.82,.82,9.60),510),
        "keeper_rush": ((1.32,1.92,14.14),(2.78,1.62,13.1),(3.64,.89,8.45),(4.36,.92,9.27),490),
        "return": ((6.75,1.83,11.8),(4.67,1.64,13.37),(2.72,.71,10.0),(.64,.67,10.86),510),
        "arrival": ((-2.35,.74,8.77),(-1.96,.63,9.42),(-.50,.48,10.2),(-.51,.49,11.13),480),
        "finish": ((-3.3,1.22,9.02),(-3.46,1.18,9.60),(-.65,.65,12.52),(-.93,.67,13.36),480),
        "goalcam": ((-3.39,.56,15.55),(-3.32,.70,16.05),(-1.42,.48,15.9),(-1.18,.70,14.16),475),
        "keeper_after": ((3.33,1.55,14.78),(3.72,1.49,14.47),(2.16,1.19,12.38),(2.18,1.27,12.51),555),
        "explain": ((-11.4,17.6,-.5),(-6.25,17.0,.4),(0,.0,7.0),(0,.0,7.5),670),
        "celebrate": ((3.35,1.44,7.30),(1.36,1.57,8.46),(.23,1.01,11.7),(.18,1.20,11.72),545),
    }
    a,b,p,q,focal=cameras[shot]
    eye=mix(u,smooth(u),.44)
    aim=mix(u,smooth(u),.52) if shot!="finish" else ease(u,.30,.77)
    target=mix(np.array(p),np.array(q),aim)
    if shot=="rolling_ball":
        target[1]+=.014*math.sin(u*12)
    if shot=="goalcam":
        target[1]+=.041*math.exp(-u*9)*math.sin(u*55)
    return Camera(tuple(mix(np.array(a),np.array(b),eye)),tuple(target),focal*SCALE)

def clip_near(cam, polygon):
    origin = cam.origin
    d = [(np.asarray(p)-origin) @ cam.forward for p in polygon]
    near = .20
    output = []
    for i, end in enumerate(polygon):
        start = polygon[i-1]
        a,b=d[i-1],d[i]
        if (a>=near)!=(b>=near):
            output.append(mix(np.asarray(start),np.asarray(end),(near-a)/(b-a)))
        if b>=near:
            output.append(end)
    return output

def poly(d, cam, polygon, fill):
    pts=clip_near(cam,polygon)
    if len(pts) < 3:
        return
    xy,_=cam.project(pts)
    d.polygon([tuple(v) for v in xy],fill=fill)

def line(d,cam,points,fill,width=2):
    xy,depth=cam.project(points)
    if min(depth)>.24:
        d.line([tuple(v) for v in xy],fill=fill,width=max(1,round(width*SCALE)),joint="curve")

def flat(x0,x1,z0,z1,y=.01):
    return [(x0,y,z0),(x1,y,z0),(x1,y,z1),(x0,y,z1)]

def rgb(hexcolor):
    col=hexcolor.removeprefix("#")
    return tuple(int(col[i:i+2],16) for i in (0,2,4))

def shade(col,factor):
    return tuple(min(255,round(c*factor)) for c in rgb(col))

def box(x,y,z,w,h,l,color):
    a,b,c,d,e,f = x,x+w,y,y+h,z,z+l
    return [
        ([(a,c,e),(b,c,e),(b,d,e),(a,d,e)],shade(color,.88)),
        ([(a,c,f),(b,c,f),(b,d,f),(a,d,f)],shade(color,.73)),
        ([(a,c,e),(a,c,f),(a,d,f),(a,d,e)],shade(color,.79)),
        ([(b,c,e),(b,c,f),(b,d,f),(b,d,e)],shade(color,.96)),
        ([(a,d,e),(b,d,e),(b,d,f),(a,d,f)],shade(color,1.16)),
    ]

def fnt(filename,size):
    path = FONT / filename
    if not path.is_file():
        path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    return ImageFont.truetype(str(path),round(size*SCALE))

SUB_FONT=fnt("arialbd.ttf",30)
LABEL_FONT=fnt("arialbd.ttf",17)
TITLE_FONT=fnt("arialbd.ttf",24)
rng=np.random.default_rng(291982)

def field_texture():
    n=1500
    grain=rng.normal(0,6,(n,n))
    noise=cv2.resize(rng.normal(0,3,(30,30)),(n,n),interpolation=cv2.INTER_CUBIC)
    bands=np.where((np.arange(n)//125)%2,6.7,-4.8)[:,None]
    base=np.stack([67+bands+grain*.64+noise,103+bands+grain+noise,65+bands+grain*.7+noise],axis=-1)
    y,x=np.mgrid[:n,:n]
    wear=np.exp(-((x-n*.50)/(n*.081))**2-((y-n*.797)/(n*.057))**2)
    wear+=.39*np.exp(-((x-n*.50)/(n*.024))**2-((y-n*.634)/(n*.036))**2)
    wear*=np.clip(.64+noise*.109+grain*.044,0,1)
    base=base*(1-wear[:,:,None]*.51)+wear[:,:,None]*.51*np.array([122,107,75])
    base=np.clip(base,0,255).astype(np.uint8)
    for _ in range(43000):
        x,z=rng.integers(0,n,size=2)
        length=int(rng.integers(1,5))
        delta=int(rng.integers(-21,32))
        p=base[z,x].astype(int)
        cv2.line(base,(x,z),(x+1,z+length),tuple(map(int,np.clip(p+delta,0,255))),1,cv2.LINE_AA)
    tile_path=HERE/"turf.jpg"
    if tile_path.is_file():
        with Image.open(tile_path) as texture:
            patch=np.asarray(texture.convert("RGB").resize((248,248), Image.Resampling.LANCZOS),dtype=np.float32)
        tiled=np.tile(patch,(7,7,1))[:n,:n]
        brightness=tiled@np.array([.21,.72,.07],dtype=np.float32)
        variation=brightness-cv2.GaussianBlur(brightness,(0,0),11)
        mapped=base.astype(np.float32)+variation[:,:,None]*np.array([.58,.71,.47])
        base=np.uint8(np.clip(mapped,0,255))
    return base

FIELD=field_texture()
FIELD_X0,FIELD_X1,FIELD_Z0,FIELD_Z1=-34,34,-36,27
GRID_Y,GRID_X=np.mgrid[:BG_H,:BG_W].astype(np.float32)
GROUND_LIGHT=np.clip(.83+GRID_X/BG_W*.15 + (GRID_Y/BG_H)*.07,.85,1.07)[:,:,None]
SHADOW_LUT=[min(255,round(i*k+c)) for k,c in ((.59,3),(.71,5),(.88,9)) for i in range(256)]
GRADE_LUT=[max(0,min(255,round((i*k-106)*1.24+111))) for k in (1.033,.994,.976) for i in range(256)]
radial=np.clip(((GRID_X-BG_W/2)/(BG_W*.77))**2+((GRID_Y-BG_H*.44)/(BG_H*.92))**2,0,1)
VIGNETTE=Image.fromarray(np.uint8(radial*43)).resize((W,H),Image.Resampling.BILINEAR)
EDGE_COLOR=Image.new("RGB",(W,H),(19,26,45))

def sky_texture():
    h,w=BG_H,1024
    sky=np.empty((h,w,3),np.float32)
    phase=np.minimum(1,np.arange(h)/630)[:,None,None]
    sky[:]=np.array([40,86,151])*(1-phase)+np.array([232,181,139])*phase
    n=np.zeros((h,w),np.float32)
    for scale,amp in ((9,.52),(21,.29),(51,.17),(103,.08)):
        a=(rng.random((scale,max(3,scale//2)))*2-1).astype(np.float32)
        n+=cv2.resize(a,(w,h),interpolation=cv2.INTER_CUBIC)*amp
    clouds=np.clip((n-.06)*3.0,0,.84)
    clouds*=np.clip(1-np.arange(h)[:,None]/690,0,1)
    cloud_col=np.array([246,227,213])
    cloud_shadow=np.roll(clouds,12,axis=0)*.17
    sky=sky*(1-cloud_shadow[:,:,None])+np.array([117,118,157])*cloud_shadow[:,:,None]
    sky=sky*(1-clouds[:,:,None])+cloud_col*clouds[:,:,None]
    return np.uint8(sky)

SKY=sky_texture()

def environment():
    faces=[]
    for k in range(7):
        z=20.5+k*.73
        faces+=box(-27,.05,z,54,.35+k*.32,.76,("#828787","#747e83","#857d79")[k%3])
    for x in range(-27,28,3):
        faces+=box(x,2.45,25.4,.14,4.25,.18,"#c6b6a2")
    for k in range(6):
        faces+=box(-27+9*k,5.3,22.0,9.05,.20,4.7,"#65707b")
        faces+=box(-27+9*k,4.5,25.8,9.06,1.0,.4,"#536071")
        faces+=box(-27+9*k,5.24,21.96,9.12,.095,.08,"#c9ab86")
        for v in range(7):
            faces+=box(-26.9+9*k+1.28*v,5.29,21.95,.045,.21,4.75,"#809194")
    for x in np.arange(-25.8,27,1.12):
        faces+=box(x,.26,19.66,.06,.94,.06,"#999e95")
    for y in (.55,.85,1.12):
        faces+=box(-26.0,y,19.63,52,.045,.048,"#a9ad9a")
    for x,z in [(-7.9,20.1),(8,20.1),(13.6,22.1)]:
        faces+=box(x,0,z,1.1,2.03,.16,"#37434a")
        faces+=box(x-.08,2.01,z-.06,1.26,.19,.28,"#bda68a")
        for i in range(7):
            faces+=box(x+i*.16,.1,z-.04,.03,1.85,.035,"#a1978b")
    for x in range(-27,28,5):
        faces+=box(x,.1,18.6,4.9,.83,.16,("#b36c42","#ded0a2","#567477","#a54d47")[x%4])
    for x in (-23,23):
        faces+=box(x,0,21,.27,10,.28,"#7a838c")
        faces+=box(x-.85,9.4,20.7,1.95,.64,.39,"#cbc0a8")
    for k in range(4):
        faces+=box(-23.8+k*0.48,9.5,20.66,.35,.39,.07,"#ffe5a4")
        faces+=box(22.2+k*0.48,9.5,20.66,.35,.39,.07,"#ffe5a4")
    for side in (-1,1):
        for i in range(7):
            z=-16+i*5.3
            x=side*21.0 - (2.6 if side<0 else 0)
            faces+=box(x,0,z,2.6,.63,5.28,"#68777a")
            faces+=box(x-side*.06,1.0,z,2.80,.09,5.28,"#bca68b")
            for step in range(3):
                step_x=x+step*.69 if side==1 else x+.7-step*.69
                faces+=box(step_x,.54+step*.22,z,.73,.28,5.29,
                          ("#838584","#777e83","#a59789")[step])
            for k in range(4):
                faces+=box(side*20.8,.55,z+k*1.48,.054,.48,.054,"#c5ad88")
            for y in (.70,.98):
                faces+=box(side*20.8,y,z,.044,.048,5.28,"#d8bba5")
        for z in (-12,-5,2,9,16):
            x=side*21.5
            faces+=box(x,1.15,z,.12,2,.12,"#858f8a")
            faces+=box(x-.21,3.02,z-.35,.54,.14,.74,"#dead6c")
            faces+=box(x-.16,2.92,z-.33,.43,.09,.65,"#e8ba72")
    faces+=box(-26.8,0,19.1,5.35,2.68,4.3,"#525d63")
    faces+=box(-27.0,2.44,18.8,5.75,.16,4.87,"#a68169")
    faces+=box(20.65,0,19.8,6.15,2.95,4.15,"#716b62")
    faces+=box(20.4,2.91,19.5,6.75,.18,4.75,"#a78a73")
    return [(np.asarray(points),col) for points,col in faces]

ENV=environment()
ENV_CENTERS=np.asarray([pts.mean(axis=0) for pts,_ in ENV])
ENV_VERTICES=np.asarray([pts for pts,_ in ENV])
ENV_COLORS=[col for _,col in ENV]
CROWD=np.asarray([(x+float(rng.uniform(-.15,.15)),.72+row*.33,21.0+row*.72)
                  for row in range(7) for x in np.arange(-26.5,27,.49)
                  if rng.random()>.19]+[(side*(21.08+row*.73),.89+row*.28,z+float(rng.uniform(-.12,.12)))
                  for side in (-1,1) for row in range(3) for z in np.arange(-14,17,.53)
                  if rng.random()>.14])
CROWD_COLORS=["#c75143","#f2d2a4","#435f77","#97836d","#4c8285","#e2ddd0","#567458"]
CROWD_DRESS=rng.integers(0,len(CROWD_COLORS),len(CROWD))
atlas_path=HERE/"terrace_texture.jpg"
TERRACE_ATLAS=np.asarray(Image.open(atlas_path).convert("RGB")) if atlas_path.is_file() else None

def terrace_material(image,cam):
    if TERRACE_ATLAS is None or cam.origin[2]>20.3:
        return False
    d=ImageDraw.Draw(image)
    tex_height,tex_width=TERRACE_ATLAS.shape[:2]
    for row in reversed(range(7)):
        z=20.44+row*.73
        floor=.37+row*.32
        low,high=round(tex_height*row/7),round(tex_height*(row+1)/7)
        texture=TERRACE_ATLAS[low:high]
        src=np.float32([(0,0),(tex_width-1,0),(tex_width-1,high-low-1),(0,high-low-1)])
        for tile,x in enumerate((-26.7,-13.35,0.,13.35)):
            screen,depth=cam.project([(x,floor+.47,z),(x+13.35,floor+.47,z),
                                      (x+13.35,floor,z),(x,floor,z)])
            if min(depth)<.25:
                continue
            left=max(0,math.floor(screen[:,0].min()))
            top=max(0,math.floor(screen[:,1].min()))
            right=min(W,math.ceil(screen[:,0].max())+1)
            bottom=min(H,math.ceil(screen[:,1].max())+1)
            if right<=left or bottom<=top:
                continue
            xy=np.float32(screen-(left,top))
            warp=cv2.getPerspectiveTransform(src,xy)
            tex=texture if tile%2==0 else texture[:,::-1].copy()
            pixels=cv2.warpPerspective(tex,warp,(right-left,bottom-top),flags=cv2.INTER_LINEAR,
                                       borderMode=cv2.BORDER_REPLICATE)
            mask=Image.new("L",(right-left,bottom-top))
            ImageDraw.Draw(mask).polygon([tuple(p) for p in xy],fill=255)
            image.paste(Image.fromarray(pixels),(left,top),mask)
        line(d,cam,[(-26.7,floor+.12,z-.07),(26.7,floor+.12,z-.07)],"#8f9486",1)
    return True

def ground(cam, twilight=0):
    yaw=math.atan2(cam.forward[0],cam.forward[2])
    shift=round(246+math.sin(yaw)*180)
    change=round(np.clip(cam.forward[1],-.48,.44)*260)
    sky=SKY[:,shift:shift+BG_W].copy()
    if change:
        indexes=np.clip(np.arange(BG_H)-change,0,BG_H-1)
        sky=sky[indexes]
    if twilight:
        sky=np.uint8(sky*(1-twilight)+np.array([49,58,118])*twilight)
    plane=np.array([
        (cam.right[0],cam.up[0],cam.forward[0]),
        (cam.right[2],cam.up[2],cam.forward[2]),
        (-cam.origin@cam.right,-cam.origin@cam.up,-cam.origin@cam.forward),
    ]).T
    tex_to_world=np.array([[(FIELD_X1-FIELD_X0)/(FIELD.shape[1]-1),0,FIELD_X0],
                           [0,(FIELD_Z1-FIELD_Z0)/(FIELD.shape[0]-1),FIELD_Z0],[0,0,1]])
    focal=cam.focal/SCALE
    viewport=np.array([[focal,0,BG_W/2],[0,-focal,BG_H*.49],[0,0,1]])
    transform=viewport@plane@tex_to_world
    grass=cv2.warpPerspective(FIELD,transform,(BG_W,BG_H),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    down=cam.forward[1]+(GRID_X-BG_W/2)/focal*cam.right[1]-(GRID_Y-BG_H*.49)/focal*cam.up[1]
    mask=(down < -0.002)
    hit=np.any(grass>0,axis=2)
    grass=np.uint8(np.clip(grass*GROUND_LIGHT+np.array([8,3,1],dtype=np.float32),0,255))
    sky[mask&hit]=grass[mask&hit]
    sky[mask&~hit]=[92,120,92]
    return Image.fromarray(sky).resize((W,H),Image.Resampling.BILINEAR)

def cast_stadium_shadows(image,cam,cast):
    """Project roof, goal and cast onto the pitch under a low sun."""
    mask=Image.new("L",(BG_W,BG_H),0)
    d=ImageDraw.Draw(mask)
    # The light arrives over the far terrace and left touchline.
    def projected(points):
        return [(x+y*.62,.004,z-y*1.12) for x,y,z in points]
    def silhouette(points,value):
        clipped=clip_near(cam,points)
        if len(clipped)<3:
            return
        xy,_=cam.project(clipped)
        d.polygon([tuple(p) for p in xy/SCALE],fill=value)
    roof=[(-27,5.3,22),(27,5.3,22),(27,5.3,26.55),(-27,5.3,26.55)]
    silhouette(projected(roof),96)
    # Goal frame casts a faint open rectangle into the six-yard box.
    xy,depth=cam.project(projected([(-3.66,0,15.03),(-3.66,2.44,15.03),
                                    (3.66,2.44,15.03),(3.66,0,15.03)]))
    if min(depth)>.24:
        d.line([tuple(p) for p in xy/SCALE],fill=65,width=4,joint="curve")
    for (x,z),_ in cast:
        top=(x+.53,z-.98)
        silhouette([(x-.16,.006,z+.06),(x+.18,.006,z+.11),
                    (top[0]+.31,.006,top[1]),(top[0]-.26,.006,top[1]-.27)],100)
        silhouette([(top[0]+.23*math.cos(theta),.006,top[1]+.22*math.sin(theta))
                    for theta in np.linspace(0,2*math.pi,15)],113)
    alpha=Image.fromarray(cv2.GaussianBlur(np.asarray(mask),(0,0),1.25)).resize((W,H),Image.Resampling.BILINEAR)
    return Image.composite(image.point(SHADOW_LUT),image,alpha)

def field_lines(d,cam):
    chalk="#e6e3c9"
    for x0,x1,z0,z1 in [(-20.16,-20.06,-1.5,15.1),(20.06,20.16,-1.5,15.1),
                            (-20.16,20.16,-1.55,-1.45),(-30,30,15,15.10),
                            (-9.2,-9.10,9.5,15.05),(9.1,9.2,9.5,15.05),(-9.2,9.2,9.45,9.55)]:
        poly(d,cam,flat(x0,x1,z0,z1),chalk)
    theta=np.linspace(math.pi+0.63,2*math.pi-.63,40)
    for a,b in zip(theta,theta[1:]):
        poly(d,cam,[(9.10*math.cos(a),.013,4+9.10*math.sin(a)),
                    (9.22*math.cos(a),.013,4+9.22*math.sin(a)),
                    (9.22*math.cos(b),.013,4+9.22*math.sin(b)),
                    (9.10*math.cos(b),.013,4+9.10*math.sin(b))],chalk)
    poly(d,cam,[(.13*math.cos(t),.02,4+.13*math.sin(t)) for t in np.linspace(0,2*math.pi,22)],chalk)

def draw_stadium(d,cam):
    verts=(ENV_VERTICES-cam.origin)@cam.rotation
    depth=verts[:,:,2]
    centers=depth.mean(axis=1)
    with np.errstate(divide="ignore",invalid="ignore"):
        screen=verts[:,:,:2]/depth[:,:,None]*(cam.focal,-cam.focal)+(W/2,H*.49)
    all_front=(depth>.2).all(axis=1)
    visible=(depth>.2).any(axis=1)&(
        (~all_front) |
        ((screen[:,:,0].max(axis=1)>=0)&(screen[:,:,0].min(axis=1)<W)&
         (screen[:,:,1].max(axis=1)>=0)&(screen[:,:,1].min(axis=1)<H)))
    indexes=np.flatnonzero(visible)
    for i in indexes[np.argsort(centers[indexes])[::-1]]:
        if all_front[i]:
            d.polygon([tuple(p) for p in screen[i]],fill=ENV_COLORS[i])
        else:
            poly(d,cam,*ENV[i])

def goal(d,cam,t):
    ripple=.155*math.sin((t-29.05)*28)*math.exp(-max(0,t-29.05)*3.1) if t>=29.05 else 0
    for x in np.linspace(-3.66,3.66,25):
        local=ripple*math.exp(-abs(x+1.6)*1.12)
        line(d,cam,[(x,0,16.66),(x,1.10,16.51+local),(x,2.23,16.38),(x,2.44,15.03)],"#c1cdc8",1)
    for y in np.linspace(0,2.23,11):
        line(d,cam,[(-3.66,y,16.66-y*.13),(3.66,y,16.66-y*.13)],"#c1cdc8",1)
        for x in (-3.66,3.66):
            line(d,cam,[(x,y,15.04),(x,y,16.66-y*.13)],"#c1cdc8",1)
    for x in (-3.66,3.66):
        line(d,cam,[(x,0,15.03),(x,2.45,15.03)],"#fff3d7",5)
        line(d,cam,[(x,2.45,15.03),(x,2.22,16.40),(x,0,16.66)],"#d5d0b6",2)
    line(d,cam,[(-3.66,2.45,15.03),(3.66,2.45,15.03)],"#fff3d7",5)

def build_cast(t, shot):
    cu=track(t,[(0,(0,3.05)),(16.0,(0,3.1)),(16.8,(0,3.95)),(21.1,(-.55,7.0)),
        (25.3,(-.75,10.45)),(28.4,(-.70,11.38)),(31.2,(-.80,12.25)),(40,(-.75,11.9))])
    ol=track(t,[(0,(4.5,-1.93)),(16.8,(4.5,-1.93)),(19.15,(3.95,5.11)),
        (23.75,(4.16,9.23)),(24.7,(3.75,9.85)),(31.2,(2.8,10.55)),(38,(.85,11.4))])
    # At the kick Olsen starts outside the arc, behind the mark, and outside the box.
    ol+=np.array([1.70,-1.60])*(1-ease(t,16.8,19.15))
    ke=track(t,[(0,(0,14.75)),(17.55,(0,14.75)),(21.1,(2.0,12.8)),
        (24.3,(3.28,10.9)),(25.4,(3.4,10.57)),(29.1,(2.1,12.05)),(40,(2.5,13.0))])
    ke+=np.array([0,.28])*(1-ease(t,16.71,19.2))
    return [(cu,"taker"),(ol,"runner"),(ke,"keeper")]

def ball_position(t):
    points=[(0,(0,.123,4)),(16.71,(0,.123,4)),(19.14,(3.63,.123,5.49)),
        (22.95,(4.06,.123,8.82)),(24.01,(3.83,.123,9.75)),(26.01,(-.51,.123,11.27)),
        (28.27,(-.53,.123,11.58)),(29.05,(-1.52,.22,15.82)),(29.54,(-1.60,.13,16.27)),
        (40,(-1.60,.123,16.27))]
    return track(t,points)

def ellipse(d, center, radii, fill, outline=None,width=1):
    x,y=center
    a,b=radii
    d.ellipse((x-a,y-b,x+a,y+b),fill=fill,outline=outline,width=max(1,int(width)))

def shadow(d,cam,x,z,s=.72):
    pts=[(x+.55+s*math.cos(t),.025,z+.37+.57*s*math.sin(t)) for t in np.linspace(0,2*math.pi,20)]
    poly(d,cam,pts,"#405553")
    if s>.4:
        pts=[(x+.15+.31*math.cos(t),.026,z+.09+.21*math.sin(t)) for t in np.linspace(0,2*math.pi,18)]
        poly(d,cam,pts,"#354748")

def character(d,cam,x,z,role,t,shot,soccer_ball,velocity):
    eye,depth=cam.project([(x,.0,z),(x,1.88,z)])
    if min(depth)<.45:
        return
    X,Y=eye[0]
    size=float(min(350*SCALE,cam.focal/depth[0]))
    if X<-size or X>W+size or Y<-2*size or Y>H+2*size:
        return
    seed={"taker":0,"runner":1,"keeper":2}[role]
    running={"taker":(16.68,29.05),"runner":(16.82,25.3),"keeper":(18.6,25.7)}[role]
    moving=running[0]<t<running[1]
    step=math.sin(t*13.7+seed*2.4)
    vx,vz=velocity
    course_screen,_=cam.project([(x+vx,.6,z+vz),(x,.6,z)])
    horizontal=float(np.clip((course_screen[0,0]-course_screen[1,0])/max(1,size)*.9,-1,1))
    stride_gain=.70+.3*abs(horizontal)
    action=step if moving else math.sin(t*2.3+seed)*.12
    if shot=="celebrate":
        moving=False
        action=.05*math.sin(t*5)
    kick=max(0.,1-abs(t-(16.73 if role=="taker" else 24.02))/.44)
    if role=="taker":
        kick=max(kick,max(0.,1-abs(t-28.35)/.37))
    lean=.095*horizontal+.037*step if moving else -.02
    cheer=max(0,math.sin((t-36)*5.7+seed*.6))**1.65 if shot=="celebrate" else 0
    bob=abs(action)*(.058 if moving else .012)+cheer*.075
    color={"taker":"#b94341","runner":"#bd4643","keeper":"#507f84"}[role]
    skin={"taker":"#ebcbaa","runner":"#f1d6af","keeper":"#e0b78f"}[role]
    hair={"taker":"#403632","runner":"#94734b","keeper":"#332f37"}[role]
    back_view=shot=="keeper_rush" and role=="keeper"
    ball_screen,ball_depth=cam.project([soccer_ball])
    orient=float(np.clip((ball_screen[0,0]-X)/max(35,size*.72),-1,1)) if ball_depth[0]>.5 else 0.
    def P(q):
        return (X+(q[0]+lean*q[1])*size,Y-(q[1]+bob)*size)
    def stroke(q, col=INK, width=.035):
        d.line([P(a) for a in q],fill=col,width=max(1,round(width*size)),joint="curve")
    def shape(q,col,outline=INK,width=.027):
        pix=[P(a) for a in q]
        d.polygon(pix,fill=col)
        if outline:
            d.line(pix+[pix[0]],fill=outline,width=max(1,round(width*size)),joint="curve")
    def dot(x,y,rx,ry,col,outline=None,w=.026):
        ellipse(d,P((x,y)),(rx*size,ry*size),col,outline,max(1,round(w*size)))

    for side in (-1,1):
        stride=(action*side*.19*stride_gain) + (kick*.30 if side==1 else 0)
        lift=(max(0,action*side)*.17+kick*.19 if side==1 else max(0,action*side)*.12)
        hip=(side*.105,.59)
        knee=(side*.11+stride*.48,.31+lift*.48)
        foot=(side*.12+stride,.06+lift)
        if side==1 and kick>.12:
            target,ball_depth=cam.project([soccer_ball])
            if ball_depth[0]>.35:
                tx=(target[0][0]-X)/size
                ty=(Y-target[0][1])/size-bob
                if abs(tx)<.95 and -.25<ty<.69:
                    foot=(mix(foot[0],tx-.08,kick),mix(foot[1],ty,kick))
                    knee=(mix(knee[0],foot[0]*.54,kick),mix(knee[1],.24+ty*.22,kick))
        stroke([hip,knee,foot],INK,.078)
        stroke([hip,knee],skin,.038)
        stroke([knee,(foot[0],foot[1]+.03)],"#eee3c5" if role!="keeper" else "#4b656e",.047)
        dot(foot[0]+.034,foot[1],.09,.044,"#363345",INK)
    raising=shot=="celebrate" and role!="keeper"
    for side in (-1,1):
        lift=(.63+.17*math.sin(t*5.7+side*.42+seed*.6) if raising else
              (.21 if role=="keeper" and shot in ("return","goalcam") else .09 if role=="keeper" else -.03))
        swing=action*.15*side
        shoulder=(side*.19,1.00)
        elbow=(side*.28+swing,.84+lift*.54)
        hand=(side*.35+swing,.73+lift)
        stroke([shoulder,elbow,hand],INK,.079)
        stroke([shoulder,elbow,hand],skin,.039)
        dot(*hand,.057,.053,("#dec994" if role=="keeper" else skin),INK)
    shape([(-.18,.80),(-.19,.62),(-.024,.60),(.025,.68),(.045,.60),(.19,.61),(.18,.82)],"#ece0c8")
    shape([(-.18,1.03),(-.24,.95),(-.185,.87),(-.145,.90),(-.174,.72),(.174,.72),
           (.15,.89),(.20,.86),(.25,.96),(.17,1.03)],color)
    if role!="keeper":
        shape([(-.18,1.02),(-.105,1.03),(-.073,.73),(-.17,.73)],"#eddec3",None)
        shape([(.18,1.02),(.095,1.03),(.08,.73),(.17,.73)],"#eddec3",None)
        stroke([(-.075,1.018),(0,.962),(.072,1.019)],"#f9d698",.022)
    else:
        stroke([(-.17,.785),(.17,.785)],"#a9b5a1",.028)
        stroke([(-.06,1.025),(0,.97),(.06,1.025)],"#ddb488",.024)
    if size>65:
        if not back_view:
            dot(-.105,.933,.018,.023,"#ffddb2")
    shape([(-.074,1.263),(.077,1.26),(.071,1.093),(.073,1.034),
           (0,1.008),(-.073,1.034)],skin,INK,.020)
    dot(-.236,1.31,.046,.065,skin,INK)
    dot(.235,1.31,.046,.065,skin,INK)
    head=[(-.214,1.30),(-.213,1.53),(-.153,1.65),(-.04,1.71),
          (.106,1.67),(.196,1.57),(.225,1.41),(.176,1.26),(.079,1.19),
          (-.038,1.17),(-.147,1.23)]
    shape(head,hair if back_view else skin)
    if back_view:
        stroke([(-.18,1.56),(-.09,1.64),(.02,1.66),(.13,1.61)],"#856c61",.025)
        shape([(-.105,1.27),(.113,1.26),(.077,1.18),(-.061,1.18)],skin)
        stroke([(-.085,.986),(0,.954),(.084,.984)],"#e6caa3",.025)
        return
    shape([(-.217,1.39),(-.249,1.56),(-.18,1.68),(-.073,1.737),
           (.077,1.73),(.201,1.665),(.230,1.553),(.174,1.515),(.126,1.594),
           (.05,1.565),(-.016,1.594),(-.12,1.551),(-.163,1.45)],hair)
    stroke([(-.176,1.621),(-.074,1.684),(.079,1.683),(.158,1.645)],"#c6936c",.012)
    anxious=role=="keeper" and (shot in ("keeper","hook_face","keeper_feet") or t>19)
    smile=shot=="celebrate" and role!="keeper"
    gaze=orient*.047
    blink=abs((t+seed*.51)%3.7-1.8)<.075
    for sign in (-1,1):
        xx=sign*.082+gaze
        dot(xx,1.414,.025,.031 if anxious and not blink else .023 if not blink else .008,INK)
        stroke([(xx-.036,1.473+(.015 if anxious else 0)),(xx+.03,1.471+(.025*sign if anxious else 0))],INK,.018)
    stroke([(.013+gaze,1.405),(.050+gaze,1.351),(.021+gaze,1.336)],"#936552",.014)
    if anxious:
        dot(.014,1.281,.044,.033 if t>18 else .017,INK)
        if t>18:
            dot(.017,1.266,.025,.008,"#bf796a")
    elif smile:
        stroke([(-.065,1.298),(-.025,1.266),(.026,1.263),(.080,1.303)],INK,.022)
    else:
        stroke([(-.057,1.279),(.010,1.269),(.073,1.292)],INK,.018)
    dot(-.139,1.335,.027,.012,"#c98773")
    dot(.150,1.339,.025,.012,"#c98773")

def sideline_props(d,cam,t):
    for x in (-19.5,19.5):
        for z in (17.7,18.1):
            line(d,cam,[(x,.05,z),(x-1.35,.37,z+.04)],"#786d64",3)
        for i in range(4):
            yy=.26+i*.076
            poly(d,cam,[(x-1.32,yy,17.66),(x,yy,17.66),(x,yy,18.25),(x-1.32,yy,18.25)],
                 ("#8a6750","#af8360")[i%2])
    # A plain, hand-painted ground sign establishes the era without a sponsor logo.
    for x,tag in [(-12.0,"DE MEER"),(12.0,"AMSTERDAM")]:
        co,depth=cam.project([(x,.55,18.47)])
        if depth[0]>4 and -50<co[0][0]<W+50 and 0<co[0][1]<H:
            scale=max(8,min(19,int(cam.focal/depth[0]*.22/SCALE)))
            d.text(tuple(co[0]),tag,font=mini_font(scale),anchor="mm",
                   fill="#f0dcaa",stroke_width=1,stroke_fill="#635649")

from functools import lru_cache
@lru_cache(maxsize=24)
def mini_font(size):
    return fnt("arialbd.ttf",size)

def football_mesh():
    """Truncate an icosahedron to form the 12 pentagons and 20 hexagons."""
    phi=(1+math.sqrt(5))/2
    corners=np.array([(0,a,b*phi) for a in (-1,1) for b in (-1,1)]+
                     [(a,b*phi,0) for a in (-1,1) for b in (-1,1)]+
                     [(b*phi,0,a) for a in (-1,1) for b in (-1,1)])
    triangles=ConvexHull(corners).simplices
    edges={}
    for n,vec in enumerate(corners):
        sigma=np.linalg.norm(corners-vec,axis=1)
        edges[n]=np.where((sigma>1.9)&(sigma<2.1))[0]
    panels=[]
    for n,neighbors in edges.items():
        pts=np.asarray([(2*corners[n]+corners[m])/3 for m in neighbors])
        normal=corners[n]/np.linalg.norm(corners[n])
        tangent=pts[0]-pts.mean(axis=0)
        tangent/=np.linalg.norm(tangent)
        across=np.cross(normal,tangent)
        order=np.argsort(np.arctan2((pts-pts.mean(axis=0))@across,(pts-pts.mean(axis=0))@tangent))
        panels.append((pts[order],normal,"#4d4450"))
    for i,j,k in triangles:
        pts=np.array([(2*corners[a]+corners[b])/3 for a,b in ((i,j),(j,i),(j,k),(k,j),(k,i),(i,k))])
        normal=pts.mean(axis=0)
        panels.append((pts,normal/np.linalg.norm(normal),"#f1e2c6"))
    radius=np.linalg.norm(panels[0][0][0])
    return [(pts/radius*.142,normal,col) for pts,normal,col in panels]

FOOTBALL=football_mesh()

def ball(d,cam,x,y,z,t):
    anchor=np.array([x,y,z])
    pts,depth=cam.project([anchor])
    if depth[0]<.43:
        return
    px,py=pts[0]
    r=min(102*SCALE,cam.focal*.14/depth[0])
    if r < .7:
        return
    if r<4.7:
        ellipse(d,(px,py),(r,r),"#f5e9cb",INK,1)
        return
    ellipse(d,(px,py),(r,r),"#83808a",INK,max(1,int(r*.105)))
    rolling=max(0,min(t-16.71,7.3))+max(0,min(t-24.01,2.0))+max(0,min(t-28.27,1.27))
    angle=rolling*13
    cs,sn=math.cos(angle),math.sin(angle)
    rx=np.array([[1,0,0],[0,cs,-sn],[0,sn,cs]])
    tilt=.33
    rz=np.array([[math.cos(tilt),-math.sin(tilt),0],[math.sin(tilt),math.cos(tilt),0],[0,0,1]])
    rotation=rx@rz
    view=cam.origin-anchor
    for panel,normal,col in FOOTBALL:
        n=normal@rotation
        if n@view<=0:
            continue
        xyz=panel@rotation+anchor
        xy,_=cam.project(xyz)
        light=.82+max(0,n@np.array([-.42,.80,-.42]))*.205
        path=[tuple(v) for v in xy]
        d.polygon(path,fill=shade(col,light))
        d.line(path+[path[0]],fill="#665a64",width=1)

def arrow(d,cam,points,fill="#f9d684"):
    line(d,cam,points,fill,4)
    end=np.asarray(points[-1]);vec=end-np.asarray(points[-2])
    vec=vec/np.linalg.norm(vec)
    perpendicular=np.array([-vec[2],0,vec[0]])
    poly(d,cam,[end,end-vec*.8+perpendicular*.37,end-vec*.8-perpendicular*.37],fill)

def flag(d,cam,x,z,t,colors):
    h=3.5
    line(d,cam,[(x,0,z),(x,h,z)],"#cebea5",2)
    middle=[]
    for i in range(9):
        u=i/8
        yy=h-u*.10+math.sin(t*4+u*6)*u*.11
        zz=z+math.sin(t*3-u*7)*.16*u
        middle.append((x+u*1.19,yy,zz))
    for i in range(8):
        a,b=middle[i:i+2]
        for j,col in enumerate(colors):
            offset=j*.171
            poly(d,cam,[(a[0],a[1]-offset,a[2]),(b[0],b[1]-offset,b[2]),
                        (b[0],b[1]-offset-.174,b[2]),(a[0],a[1]-offset-.174,a[2])],col)

def draw_frame(t,captions):
    start,end,shot=next((a,b,c) for a,b,c in SHOTS if a<=t<b)
    u=(t-start)/(end-start)
    cam=look(shot,u)
    if shot=="boot":
        visual=16.41+u*.68
    elif shot=="hook_face":
        visual=14.5+u*.72
    elif shot=="explain":
        visual=16.1 + u*13
    else:
        visual=t
    roles=build_cast(visual,shot)
    image=cast_stadium_shadows(ground(cam,.17 if shot in ("keeper","waiting") else 0),cam,roles)
    d=ImageDraw.Draw(image)
    draw_stadium(d,cam)
    textured_crowd=terrace_material(image,cam)
    xy,depths=cam.project(CROWD)
    valid=np.where((depths>2)&(xy[:,0]>-10)&(xy[:,0]<W+10)&(xy[:,1]>-10)&(xy[:,1]<H+10))[0]
    if textured_crowd:
        valid=valid[CROWD[valid,2]<19]
    for i in valid[np.argsort(depths[valid])[::-1]]:
        x,y=xy[i]
        r=cam.focal*.098/depths[i]
        ellipse(d,(x,y+r),(r*1.26,r*1.26),CROWD_COLORS[CROWD_DRESS[i]])
        ellipse(d,(x,y-r*.42),(r*.62,r*.72),"#e2b891")
    for x,z in [(-8.8,20.1),(10.5,19.95),(16,21.1),(-16.4,21.1)]:
        flag(d,cam,x,z,t,("#e1d2b9","#9e4a4a","#e1d2b9"))
    sideline_props(d,cam,t)
    field_lines(d,cam)
    backdrop = globals().get("PICTURE_BACKDROP")
    if backdrop is not None:
        image=backdrop(image,cam,shot,t)
        d=ImageDraw.Draw(image)
    after=dict((role,pos) for pos,role in build_cast(min(39.999,visual+.17),shot))
    before=dict((role,pos) for pos,role in build_cast(max(0,visual-.17),shot))
    bx,by,bz=ball_position(visual)
    shadow(d,cam,bx,bz,.22)
    goal_center=np.array([0,0,15.8])
    items=[(float((goal_center-cam.origin)@cam.forward),"goal",None)]
    items += [(float((np.array([x,0,z])-cam.origin)@cam.forward),role,(x,z)) for (x,z),role in roles]
    items.append((float((np.array([bx,by,bz])-cam.origin)@cam.forward),"ball",(bx,by,bz)))
    for _,role,pos in sorted(items,reverse=True,key=lambda item:item[0]):
        if role=="goal":
            goal(d,cam,t)
        elif role=="ball":
            ball(d,cam,*pos,visual)
        else:
            character(d,cam,*pos,role,visual,shot,(bx,by,bz),(after[role]-before[role])*2.9)
    if shot=="explain":
        arrow(d,cam,[(0,.035,4),(3.6,.035,5.4)])
        if u>.55:
            arrow(d,cam,[(4.0,.035,9.7),(-.55,.035,11.3)],"#adede3")
        if u>.87:
            arrow(d,cam,[(-.55,.035,11.4),(-1.55,.035,15.65)])
    if shot=="establish":
        d.text((W/2,H*.288),"AMSTERDAM  •  1982",font=LABEL_FONT,fill="#fff2d6",stroke_width=round(2*SCALE),stroke_fill="#352d3a",anchor="mm")
    if shot=="explain":
        d.text((W/2,H*.24),"HOW IT WORKED",font=LABEL_FONT,fill="#fff2d6",stroke_width=round(2*SCALE),stroke_fill="#2a2537",anchor="mm")
        tag,point=("FORWARD",(2.2,.04,5.14)) if u<.55 else ("RETURN",(1.75,.04,10.48))
        xy,depth=cam.project([point])
        if depth[0]>.25 and W*.12<xy[0][0]<W*.88:
            d.text((xy[0][0],xy[0][1]-19*SCALE),tag,font=mini_font(12),fill="#fbe6b1",
                   stroke_width=max(1,round(SCALE)),stroke_fill="#383747",anchor="mm")
    if shot=="celebrate" and t>37:
        d.text((W/2,H*.293),"CRUYFF  +  OLSEN",font=LABEL_FONT,fill="#fff2d6",stroke_width=round(2*SCALE),stroke_fill="#30283a",anchor="mm")
    image=Image.composite(EDGE_COLOR,image.point(GRADE_LUT),VIGNETTE)
    d=ImageDraw.Draw(image)
    active=next((word for a,b,word in captions if a<=t<b),"")
    if active:
        d.text((W/2,H*.655),active,font=SUB_FONT,fill="#fff9ec",anchor="mm",stroke_width=round(3*SCALE),stroke_fill="#211f30")
    return image

def main():
    import json
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview",action="store_true")
    parser.add_argument("--sheets",action="store_true")
    parser.add_argument("--output",type=Path,default=HERE/"review.mp4")
    parser.add_argument("--soundtrack",type=Path,default=HERE/"mix.wav")
    parser.add_argument("--captions",type=Path,default=HERE/"captions.json")
    parser.add_argument("--until",type=float,default=DURATION,help="Render a prefix for patching an earlier draft")
    parser.add_argument("--from",dest="start",type=float,default=0,help="First frame time for a repair render")
    parser.add_argument("--silent",action="store_true")
    args=parser.parse_args()
    captions=json.loads(args.captions.read_text(encoding="utf-8"))
    if args.sheets:
        columns=6
        sheet=Image.new("RGB",(columns*192,math.ceil(len(SHOTS)/columns)*427),"#181a25")
        for i,(a,b,shot) in enumerate(SHOTS):
            frame=draw_frame(a+(b-a)*.56,captions)
            frame.thumbnail((192,414))
            x=i%columns*192;y=i//columns*427
            sheet.paste(frame,(x,y))
            ImageDraw.Draw(sheet).text((x+5,y+350),f"{a:04.1f}  {shot}",font=LABEL_FONT,fill="white")
        sheet.save(args.output)
        return
    rate=12 if args.preview else FPS
    if not 0<=args.start<args.until<=DURATION:
        parser.error("The render range must be within the episode")
    if (args.start or args.until<DURATION) and not args.silent:
        parser.error("Partial renders require --silent")
    width,height=(480,854) if args.preview else (1080,1920)
    sound_input=[] if args.silent else ["-i",str(args.soundtrack)]
    sound_options=["-an"] if args.silent else ["-c:a","aac","-b:a","160k","-af","loudnorm=I=-16:TP=-1.5:LRA=9","-ar","48000"]
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
         "-s",f"{W}x{H}","-r",str(rate),"-i","-",*sound_input,
         "-vf",f"scale={width}:{height}:flags=lanczos","-c:v","libx264","-preset","veryfast",
         "-crf","20","-pix_fmt","yuv420p",*sound_options,"-movflags","+faststart",str(args.output)]
    process=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        with process.stdin as stream:
            for i in range(round(rate*args.start),round(rate*args.until)):
                stream.write(draw_frame(i/rate,captions).tobytes())
                if i%(rate*5)==0:
                    print(f"Rendered {i/rate:.0f}/{args.until:g} seconds",flush=True)
    finally:
        code=process.wait()
    if code:
        raise RuntimeError(f"FFmpeg exited with {code}")
    print(args.output.resolve())

if __name__=="__main__":
    main()
