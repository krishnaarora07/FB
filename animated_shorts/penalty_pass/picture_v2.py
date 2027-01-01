"""A picture-only revision of The Penalty Pass."""
import argparse
import math
from pathlib import Path
import json
import subprocess

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

import render as scene

HERE = Path(__file__).resolve().parent
W,H,S = scene.W,scene.H,scene.SCALE
INK = "#221d2a"
PLATES = {
    "tunnel": Image.open(HERE/"tunnel_matte.jpg").convert("RGB"),
    "terrace": Image.open(HERE/"stadium_matte.jpg").convert("RGB"),
    "goal": Image.open(HERE/"goal_matte.jpg").convert("RGB"),
    "runner": Image.open(HERE/"runner_matte.jpg").convert("RGB"),
    "boot": Image.open(HERE/"boot_matte.jpg").convert("RGB"),
}
SKY_ASSET = ImageOps.fit(Image.open(HERE/"sky_matte.jpg").convert("RGB"),(1090,854))
MOTIONS = {
    "boot": ((1.03,.31,2.87),(1.44,.43,3.01),(.04,.26,3.90),(.50,.38,4.24),528),
    "hook_face": ((1.11,1.51,12.89),(.67,1.50,13.21),(.01,1.40,15.00),(.03,1.36,15.01),605),
    "keeper": ((1.55,1.57,11.45),(.55,1.55,12.48),(0,1.31,15),(0,1.34,15),578),
    "keeper_feet": ((1.15,.27,13.20),(.49,.31,13.60),(.04,.21,15.03),(.13,.23,15.04),560),
    "the_line": ((7.45,.27,-2.18),(7.13,.31,-2.10),(6.14,.29,-3.48),(6.02,.32,-3.28),480),
    "goalcam": ((-3.49,.34,15.53),(-3.14,.40,15.91),(-1.39,.28,15.68),(-1.68,.62,15.28),490),
    "keeper_after": ((3.16,1.48,14.55),(3.09,1.50,14.22),(2.14,1.35,12.42),(2.15,1.38,12.48),578),
}
base_look=scene.look
base_flag=scene.flag
base_draw=scene.draw_frame
base_ball=scene.ball
base_shadows=scene.cast_stadium_shadows
base_set=scene.draw_stadium
base_goal=scene.goal
TURF_IMAGE=np.asarray(Image.open(HERE/"turf.jpg").convert("L"),dtype=np.float32)
TURF_DETAIL=TURF_IMAGE-cv2.GaussianBlur(TURF_IMAGE,(0,0),8.5)
DETAIL_X=np.arange(W,dtype=np.float32)[None,:]-W*.5
DETAIL_Y=np.arange(H,dtype=np.float32)[:,None]-H*.49
random=np.random.default_rng(1982)
tile_z,tile_x=np.meshgrid(np.arange(-7.0,17.0,.17),np.arange(-13.5,13.5,.17))
blade_x=tile_x.ravel()+random.uniform(-.08,.08,tile_x.size)
blade_z=tile_z.ravel()+random.uniform(-.08,.08,tile_z.size)
blade_h=random.uniform(.012,.038,tile_x.size)
BLADES=np.stack((blade_x,np.zeros_like(blade_x),blade_z),axis=1)
BLADE_TIPS=BLADES+np.stack((blade_h*.35,blade_h,blade_h*.42),axis=1)

def town():
    pieces=[]
    for i in range(24):
        x=-44.+i*3.62+random.uniform(-.31,.31)
        z=36.8+random.uniform(-1.8,3.9)
        w=random.uniform(2.8,3.52)
        height=random.uniform(5.85,9.35)
        color=("#9c8179","#8b7774","#998786","#877b7c","#9b8379")[i%5]
        pieces.extend(scene.box(x,0,z,w,height,3.5,color))
        front=[(x,height,z),(x+w,height,z),(x+w*.52,height+1.62,z)]
        pieces.append((front,scene.shade(color,.80)))
        pieces.append(([(x,height,z),(x+w*.52,height+1.62,z),
                        (x+w*.52,height+1.62,z+3.5),(x,height,z+3.5)],"#746c75"))
        for level in (3.8,5.5,7.2):
            if level+.92>height:continue
            for center in (x+w*.29,x+w*.73):
                pieces.append(([(center-.23,level,z-.017),(center+.25,level,z-.017),
                                (center+.25,level+.90,z-.017),(center-.23,level+.90,z-.017)],"#655f70"))
                pieces.append(([(center-.28,level-.06,z-.021),(center+.29,level-.06,z-.021),
                                (center+.29,level,z-.021),(center-.28,level,z-.021)],"#b0a093"))
    return [(np.asarray(p),c) for p,c in pieces]

TOWN=town()
TOWN_MESH=np.asarray([p for p,_ in TOWN if len(p)==4])
TOWN_INKS=[c for p,c in TOWN if len(p)==4]
TOWN_GABLES=[(p,c) for p,c in TOWN if len(p)==3]

def look(shot,u):
    action_time={key:(a,b) for a,b,key in scene.SHOTS}
    if shot in ("rolling_ball","chase","return","goalcam"):
        start,end=action_time[shot]
        t=scene.mix(start,end,u)
        bx,_,bz=scene.ball_position(t)
        path={role:pos for pos,role in scene.build_cast(t,shot)}
        rx,rz=path["runner"]
        kx,kz=path["keeper"]
        if shot=="rolling_ball":
            ex=bx+scene.mix(2.05,1.57,u)
            ez=bz-scene.mix(1.05,.90,u)
            eye=(ex,.27+u*.09,ez)
            target=(bx+.16,.30+.12*u,bz+.19)
            focal=502
        elif shot=="chase":
            theta=scene.mix(-.84,.07,u)
            eye=(rx+4.8*math.cos(theta),scene.mix(1.47,1.24,u),rz+4.8*math.sin(theta))
            target=(rx*.64+kx*.36,.86,rz*.67+kz*.33)
            focal=498
        elif shot=="return":
            eye=(scene.mix(6.8,4.9,u),scene.mix(1.92,1.57,u),scene.mix(11.68,13.52,u))
            aim_x=scene.mix(2.85,bx,.64*scene.ease(t,23.7,25.8))
            target=(aim_x,.70,scene.mix(10.18,11.11,u))
            focal=500
        else:
            eye=(scene.mix(-3.65,-3.48,u),scene.mix(.40,.48,u),scene.mix(15.40,15.52,u))
            target=(scene.mix(-1.45,bx,.35),.25+.023*math.sin(u*43)*math.exp(-u*6),
                    scene.mix(15.31,bz,.48))
            focal=502
        return scene.Camera(eye,target,focal*S)
    if shot not in MOTIONS:
        return base_look(shot,u)
    a,b,p,q,f=MOTIONS[shot]
    inertia=.65*u+.35*scene.smooth(u)
    eye=scene.mix(np.asarray(a),np.asarray(b),inertia)
    target=scene.mix(np.asarray(p),np.asarray(q),inertia)
    if shot=="goalcam":
        target[1]+=.023*math.sin(u*50)*math.exp(-u*6)
    return scene.Camera(tuple(eye),tuple(target),f*S)

def bend(a,b,bulge):
    x=(a[0]+b[0])/2+bulge
    return x,(a[1]+b[1])/2-.035

def character(draw,cam,x,z,role,t,shot,soccer_ball,velocity, *, image_pose=None,image_ball=None,image_gaze=-.45):
    if image_pose is None:
        projected,depth=cam.project([(x,0,z)])
        if depth[0]<.42:return
        xx,yy=projected[0]
        scale=min(380*S,cam.focal/depth[0])
        target,bd=cam.project([soccer_ball])
        gaze=float(np.clip((target[0][0]-xx)/max(35,scale),-1,1)) if bd[0]>.25 else 0
        v,_=cam.project([(x+velocity[0],0,z+velocity[1]),(x,0,z)])
        direction=float(np.clip((v[0,0]-v[1,0])/scale,-1,1))
        strike_target=((target[0][0]-xx)/scale,(yy-target[0][1])/scale) if bd[0]>.25 else None
    else:
        xx,yy,scale=image_pose
        gaze=image_gaze
        direction=-.35
        strike_target=((image_ball[0]-xx)/scale,(yy-image_ball[1])/scale) if image_ball else None
    if xx < -scale or xx > W+scale or yy < -scale or yy > H+scale*2:return
    order={"taker":0,"runner":1,"keeper":2}[role]
    speed=float(np.linalg.norm(velocity))
    run=min(1,speed/.95)
    phase=t*13.6+order*2.2
    reaction=shot in ("hook_face","keeper_after") and role=="keeper"
    defending=role=="keeper" and shot in ("keeper","hook_face","keeper_feet")
    winning=shot=="celebrate" and role!="keeper"
    stage=t-36
    cheer=max(0,math.sin(stage*5.5-order*.66))**1.56 if winning else 0.
    nod=.022*math.sin(t*5.1+order)
    body_shift=-.025 if defending else .09*direction*run
    lift=.062*abs(math.sin(phase))*run+.13*cheer
    back=shot=="keeper_rush" and role=="keeper"
    skin=("#eedac0","#f2debb","#e7c8a9")[order]
    bright=("#fff0d7","#fff1d1","#fce7c5")[order]
    low=("#c5967d","#bc946e","#ba866e")[order]
    hair=("#47342b","#90652f","#2c2832")[order]
    hair_rim=("#b4804d","#dca861","#82748b")[order]
    shirt=("#a82d35","#b23b3c","#547379")[order]
    trim=("#e8ddd0","#f2e0c5","#a8c3ad")[order]
    sock=("#ded5ca","#e9d8bd","#688186")[order]
    def P(p):return (xx+(p[0]+body_shift*p[1])*scale, yy-p[1]*scale)
    def face(p):return P((p[0]+gaze*.043,p[1]+lift+nod-.055))
    def stroke(pts,fill=INK,w=.034,head=False):
        xy=[(face if head else P)(v) for v in pts]
        pixels=max(1,round(scale*w))
        draw.line(xy,fill=fill,width=pixels,joint="curve")
        for x1,y1 in (xy[0],xy[-1]):
            rr=pixels/2
            draw.ellipse((x1-rr,y1-rr,x1+rr,y1+rr),fill=fill)
    def shape(pts,fill,outline=INK,w=.028,head=False):
        xy=[(face if head else P)(v) for v in pts]
        draw.polygon(xy,fill=fill)
        if outline:
            draw.line(xy+[xy[0]],fill=outline,width=max(1,round(w*scale)),joint="curve")
    def oval(p,rx,ry,fill,outline=None,w=.029,head=False):
        x1,y1=(face if head else P)(p)
        draw.ellipse((x1-rx*scale,y1-ry*scale,x1+rx*scale,y1+ry*scale),fill=fill,
                     outline=outline,width=max(1,round(w*scale)))
    kick_times={"taker":(16.72,28.28),"runner":(24.01,),"keeper":()}[role]
    pulse=max([max(0,1-abs(t-k)/.31) for k in kick_times],default=0.)
    for side in (-1,1):
        angle=math.sin(phase+(0 if side==1 else math.pi))
        stride=angle*.21*run
        up=max(0,math.cos(phase+(0 if side==1 else math.pi)))*.15*run
        spread=.032 if defending else 0
        foot=(side*(.13+spread)+stride,.046+up+cheer*.04)
        knee=(side*.122+stride*.7,.29+up*.65+lift*.19)
        hip=(side*.12,.62+lift)
        if side==1 and pulse and strike_target is not None:
            tx,ty=strike_target
            if abs(tx)<.82 and -.16<ty<.50:
                foot=(scene.mix(foot[0],tx-.073,pulse),scene.mix(foot[1],max(.042,ty),pulse))
                knee=bend(hip,foot,.094)
        stroke([hip,knee,foot],INK,.080)
        stroke([hip,knee],skin,.042)
        stroke([knee,foot],sock,.047)
        stroke([(knee[0]-.013,knee[1]-.042),(knee[0]+.019,knee[1]-.045)],shirt,.025)
        oval((foot[0]+(.025 if side==1 else -.026),foot[1]),.102,.053,"#453a49",INK,.027)
        stroke([(foot[0]-.026,foot[1]+.015),(foot[0]+.036,foot[1]+.021)],"#958484",.014)
    for side in (-1,1):
        swing=math.sin(phase+side*1.42)*run
        shoulder=(side*.197,1.022+lift)
        reach=.11 if defending else 0
        rise=(.14+.21*scene.ease(t,2.10,2.72) if shot=="hook_face" and reaction
              else .15+.085*math.sin((t-29.7)*4.8) if reaction else 0)
        if winning:
            reach=.10
            rise=.52+.16*math.sin(stage*4.9+side*.68)
        hand=(side*(.365+reach)+.075*swing,.755+lift+rise+.06*swing)
        elbow=(side*(.294+reach*.47)+.087*swing,.85+lift+rise*.46)
        stroke([shoulder,elbow,hand],INK,.080)
        stroke([shoulder,elbow,hand],skin if role!="keeper" else shirt,.043)
        oval(hand,.058 if role!="keeper" else .076,.056,skin if role!="keeper" else "#ece1cc",INK)
        if role=="keeper":
            stroke([(hand[0]-.036,hand[1]-.025),(hand[0]+.028,hand[1]+.012)],"#aa9c8e",.014)
    l=lift
    shape([(-.176,.77+l),(-.187,.62+l),(-.034,.589+l),(0,.66+l),(.039,.589+l),
           (.183,.619+l),(.173,.77+l)],"#3f4152" if role=="keeper" else "#d7d0c3")
    shape([(-.172,1.038+l),(-.237,1.001+l),(-.252,.908+l),(-.171,.872+l),
           (-.151,.927+l),(-.182,.729+l),(.173,.723+l),(.16,.923+l),
           (.197,.87+l),(.261,.916+l),(.237,1.002+l),(.165,1.039+l)],shirt)
    if role!="keeper":
        shape([(-.165,1.027+l),(-.098,1.037+l),(-.081,.727+l),(-.170,.735+l)],trim,None)
        shape([(.178,1.025+l),(.093,1.037+l),(.076,.727+l),(.170,.735+l)],trim,None)
        stroke([(-.154,.776+l),(-.116,.760+l),(-.100,.774+l)],"#c2ac9e",.014)
        if scale>100*S:
            stroke([(-.216,.977+l),(-.188,.986+l),(-.177,.972+l)],"#f4d6b3",.012)
            stroke([(.103,.898+l),(.135,.867+l),(.122,.817+l)],"#bda99b",.012)
            stroke([(-.043,.756+l),(-.014,.769+l),(.03,.763+l)],"#d7776e",.013)
    else:
        stroke([(-.165,.802+l),(.158,.802+l)],trim,.036)
        stroke([(-.171,.767+l),(.166,.766+l)],"#35525d",.017)
    stroke([(-.072,1.028+l),(.003,.963+l),(.078,1.03+l)],"#e7be9a",.019)
    shape([(-.071,1.205+l),(.082,1.21+l),(.077,1.032+l),(0,1.008+l),(-.077,1.037+l)],
          low,INK,.022)
    oval((-.240,1.390),.044,.066,skin,INK,head=True)
    oval((.241,1.391),.043,.061,low,INK,head=True)
    oval((0,1.475),.252,.280,hair if back else skin,INK,.033,head=True)
    if back:
        stroke([(-.188,1.62),(-.084,1.702),(.067,1.715),(.151,1.656)],hair_rim,.020,head=True)
        return
    oval((-.075,1.484),.159,.204,bright,head=True)
    shape([(-.248,1.463),(-.247,1.583),(-.207,1.694),(-.129,1.746),(-.018,1.775),
           (.100,1.761),(.195,1.714),(.247,1.615),(.248,1.500),(.201,1.498),
           (.147,1.604),(.058,1.588),(-.007,1.622),(-.132,1.588),(-.188,1.487)],hair,INK,.027,True)
    stroke([(-.177,1.658),(-.103,1.703),(-.023,1.72),(.077,1.708),(.157,1.659)],hair_rim,.019,head=True)
    blink=abs((t+order*.278)%3.83-1.58)<.068
    for side in (-1,1):
        bx=side*.098+gaze*.023
        rise=.027 if reaction else -.013 if defending else 0
        stroke([(bx-.046,1.534+rise+side*.007),(bx-.008,1.551+rise),(bx+.042,1.538+rise)],
               INK,.020,True)
        if blink:
            stroke([(bx-.031,1.462),(bx+.032,1.463)],INK,.016,True)
        else:
            oval((bx,1.469),.041,.050 if reaction else .040,"#fff8e5",INK,.012,True)
            oval((bx+gaze*.016,1.469),.021,.029 if reaction else .026,INK,head=True)
            oval((bx-.008+gaze*.016,1.481),.006,.007,"#fff8e5",head=True)
    stroke([(.020,1.450),(.045,1.404),(.013,1.387)],low,.017,True)
    for side in (-1,1):
        oval((side*.150,1.363),.025,.011,"#d1937d",head=True)
    if reaction:
        oval((.025,1.307),.048,.043,INK,head=True)
        oval((.02,1.287),.023,.010,"#ba776d",head=True)
    elif winning:
        shape([(-.070,1.324),(.079,1.332),(.052,1.275),(-.024,1.267)],INK,None,head=True)
        stroke([(-.058,1.321),(.065,1.327)],"#fff4e6",.017,True)
    elif defending or pulse>.28 or run>.65:
        stroke([(-.047,1.304),(.031,1.317),(.066,1.306)],INK,.019,True)
    else:
        stroke([(-.079,1.311),(-.015,1.295),(.042,1.303),(.072,1.322)],INK,.019,True)

def plate(frame_name,t,cues):
    asset=PLATES["terrace" if frame_name=="celebration" else "goal" if frame_name=="boots" else frame_name]
    times={"boot":(0,2.1),"tunnel":(3.6,5.12),"terrace":(5.12,6.57),"goal":(2.1,3.6) if t<4 else (7.4,9.5),
           "boots":(9.5,11.4),"runner":(11.4,13.75),"celebration":(36,40)}[frame_name]
    u=scene.transition(t,*times)
    push={"boot":.24,"tunnel":.073,"terrace":.097,"goal":.27,"boots":.24,"runner":.105,"celebration":.19}[frame_name]
    start_zoom=1.48 if frame_name=="goal" and t<4 else 1.21 if frame_name=="goal" else 2.58 if frame_name=="boots" else 1.024
    zoom=start_zoom+push*scene.smooth(u)
    cw,ch=asset.width/zoom,asset.height/zoom
    cx=asset.width*(.50+.015*(u-.2))
    cy=asset.height*(.51-.008*u)
    if frame_name=="goal" and t<4:
        cy=asset.height*(.58-.028*u)
    elif frame_name=="goal":
        cy=asset.height*.57
    elif frame_name=="celebration":
        cy=asset.height*(.56+.012*u)
    elif frame_name=="boots":
        cy=asset.height*(.710-.011*u)
    elif frame_name=="runner":
        cy=asset.height*.537
    elif frame_name=="boot":
        cy=asset.height*(.465+.026*u)
    left=max(0,min(asset.width-cw,cx-cw/2))
    top=max(0,min(asset.height-ch,cy-ch/2))
    picture=asset.crop((round(left),round(top),round(left+cw),round(top+ch)))
    picture=picture.resize((W,H),Image.Resampling.LANCZOS)
    # A depth-dependent lateral shift gives the ground and the vertical
    # architecture different motion during a virtual dolly.
    depth=np.clip((DETAIL_Y+H*.49-H*.47)/(H*.52),0,1)
    drift=np.float32((u-.44)*W*.041)
    map_x=np.broadcast_to(DETAIL_X+W*.5+depth*drift,(H,W)).copy()
    map_y=np.broadcast_to(DETAIL_Y+H*.49,(H,W)).copy()
    bitmap=cv2.remap(np.asarray(picture),map_x,map_y,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    picture=Image.fromarray(bitmap)
    if frame_name in ("tunnel","boot"):
        # Small lit motes drift at different speeds through the near layer.
        light=ImageDraw.Draw(picture,"RGBA")
        for i in range(24):
            x=((.137+i*.113+t*(.019+(i%5)*.005))%1)*W
            y=((.285+i*.081-t*(.018+(i%3)*.007))%.68+.13)*H
            intensity=round((14+(i%5)*9)*max(0,math.sin(i*5.8+t*2.07)))
            if intensity<5 or (frame_name=="tunnel" and x<W*.32):
                continue
            radius=(.32+(i%4)*.32)*S
            light.ellipse((x-radius,y-radius,x+radius,y+radius),
                          fill=(255,219,158,intensity))
    draw=ImageDraw.Draw(picture)
    def place(a,b):
        actual_y=(b*asset.height-top)*H/ch
        motion=np.clip((actual_y-H*.47)/(H*.52),0,1)*drift
        return (a*asset.width-left)*W/cw-motion,actual_y
    def ground_shadow(x,y,r):
        mask=Image.new("L",(W,H))
        shade=ImageDraw.Draw(mask)
        shade.ellipse((x-r*.72,y-r*.09,x+r*.69,y+r*.12),fill=124)
        shade.polygon([(x-r*.19,y-r*.02),(x+r*.14,y-r*.06),
                       (x+r*1.71,y+r*.33),(x+r*1.40,y+r*.47)],fill=62)
        return Image.composite(Image.new("RGB",(W,H),"#282431"),picture,
                               mask.filter(ImageFilter.GaussianBlur(max(1,2.3*S))))
    if frame_name=="boot":
        fx,fy=place(.365+.014*scene.ease(u,.1,.6),.534)
        touch=scene.ease(u,.44,.94)
        bx,by=place(.55+.243*touch,.532-.013*touch)
        radius=W*(.059-.014*touch)*zoom
        zscale=W*.62*zoom
        picture=ground_shadow(fx,fy,zscale)
        picture=ground_shadow(bx,by,radius*1.25)
        draw=ImageDraw.Draw(picture)
        replay_clock=16.42+u*.66
        character(draw,None,0,0,"taker",replay_clock,"boot",None,(0,0),
                  image_pose=(fx,fy,zscale),image_ball=(bx,by-radius*.68))
        focal=W*1.17
        virtual=scene.Camera((0,.3,0),(0,.3,1),focal)
        z=focal*.14/radius
        ball_x=(bx-W*.5)*z/focal
        ball_y=.3+(H*.49-(by-radius))*z/focal
        base_ball(draw,virtual,ball_x,ball_y,z,replay_clock)
    elif frame_name=="tunnel":
        foot_x=W*(.66-.047*u)
        foot_y=H*(.655+.014*u)
        shadow=Image.new("L",(W,H)); shade=ImageDraw.Draw(shadow)
        shade.ellipse((foot_x-W*.21,foot_y-H*.013,foot_x+W*.085,foot_y+H*.016),fill=95)
        shade.polygon([(foot_x,foot_y),(foot_x+W*.06,foot_y-H*.006),
                       (foot_x-W*.21,foot_y+H*.089),(foot_x-W*.26,foot_y+H*.075)],fill=79)
        shadow=shadow.filter(ImageFilter.GaussianBlur(4*S))
        picture=Image.composite(Image.new("RGB",(W,H),"#252638"),picture,shadow)
        draw=ImageDraw.Draw(picture)
        character(draw,None,0,0,"taker",t,"tunnel",None,(.6,.25),image_pose=(foot_x,foot_y,W*(.196+.015*u)))
        draw.text((W*.56,H*.36),"AMSTERDAM · 1982",anchor="mm",font=scene.LABEL_FONT,fill="#fff3dc",
                  stroke_width=round(2*S),stroke_fill=INK)
    elif frame_name in ("goal","boots"):
        fx,fy=place(.505+.012*math.sin(t*2),.692)
        zscale=W*(.243 if t<4 else .224)*zoom
        picture=ground_shadow(fx,fy,zscale)
        draw=ImageDraw.Draw(picture)
        character(draw,None,0,0,"keeper",t,"hook_face" if t<4 else "keeper_feet" if frame_name=="boots" else "keeper",None,(0,0),
                  image_pose=(fx,fy,zscale))
    elif frame_name=="runner":
        fx,fy=place(.626,.650)
        zscale=W*.246*zoom
        picture=ground_shadow(fx,fy,zscale)
        draw=ImageDraw.Draw(picture)
        character(draw,None,0,0,"runner",t,"waiting",None,(0,0),image_pose=(fx,fy,zscale))
    elif frame_name=="terrace":
        fx,fy=place(.76-.16*scene.smooth(u),.73+.014*u)
        zscale=W*(.225+.018*u)*zoom
        picture=ground_shadow(fx,fy,zscale)
        draw=ImageDraw.Draw(picture)
        character(draw,None,0,0,"taker",t,"entrance",None,(-.8,.6),image_pose=(fx,fy,zscale))
    elif frame_name=="celebration":
        join=scene.ease(t,36.42,37.65)
        x1,y1=place(.45+.023*join,.750)
        x2,y2=place(.705-.030*join,.782)
        zscale=W*.222*zoom
        picture=ground_shadow(x1,y1,zscale)
        picture=ground_shadow(x2,y2,zscale*1.08)
        draw=ImageDraw.Draw(picture)
        character(draw,None,0,0,"taker",t,"celebrate",None,(0,0),image_pose=(x1,y1,zscale),image_gaze=.7)
        character(draw,None,0,0,"runner",t,"celebrate",None,(0,0),image_pose=(x2,y2,zscale*1.08),image_gaze=-.76)
        draw.text((W/2,H*.27),"CRUYFF + OLSEN",font=scene.LABEL_FONT,anchor="mm",
                  fill="#fff1d8",stroke_fill=INK,stroke_width=max(1,round(2*S)))
    active=next((s for a,b,s in cues if a<=t<b),"")
    if active:
        draw.text((W/2,H*.655),active,font=scene.SUB_FONT,fill="#fff9ec",anchor="mm",
                  stroke_width=round(3*S),stroke_fill="#211f30")
    return picture

def ball(d,cam,x,y,z,t):
    base_ball(d,cam,x,y,z,t)
    # Small pieces of turf visibly separate from the shoe at each touch.
    for j,(kick,origin) in enumerate(((16.71,(0,4)),(24.01,(3.83,9.75)),(28.27,(-.53,11.58)))):
        elapsed=t-kick
        if not 0<elapsed<.41:
            continue
        ox,oz=origin
        for k in range(8):
            angle=.71*k+j*.9
            speed=.58+(k%4)*.255
            y=.025+(.68+.12*(k%4))*elapsed-2.1*elapsed**2
            if y<.015:continue
            pos=[(ox+math.cos(angle)*speed*elapsed,y,oz+math.sin(angle)*speed*elapsed)]
            p,distance=cam.project(pos)
            if distance[0]>.23:
                size=max(1,round(cam.focal/distance[0]*.007))
                scene.ellipse(d,p[0],(size,size*.65),"#a79163" if k%2 else "#4f5335")

def stadium(d,cam):
    view=(TOWN_MESH-cam.origin)@cam.rotation
    zz=view[:,:,2]
    with np.errstate(divide="ignore",invalid="ignore"):
        xy=view[:,:,:2]/zz[:,:,None]*(cam.focal,-cam.focal)+(W/2,H*.49)
    visible=np.flatnonzero((zz>.28).all(axis=1)&(xy[:,:,0].max(axis=1)>=0)&
                           (xy[:,:,0].min(axis=1)<W)&(xy[:,:,1].max(axis=1)>=0)&
                           (xy[:,:,1].min(axis=1)<H))
    for i in visible[np.argsort(zz[visible].mean(axis=1))[::-1]]:
        d.polygon([tuple(p) for p in xy[i]],fill=TOWN_INKS[i])
    for polygon,col in TOWN_GABLES:
        scene.poly(d,cam,polygon,col)
    base_set(d,cam)
    for index,x in enumerate(np.arange(-24.5,24,4.3)):
        for step in range(4):
            y=.08+step*.16
            line=[(x,y,18.44),(x+3.25,y,18.44)]
            scene.line(d,cam,line,("#918475","#665f61","#83776b","#594f56")[step],1)
        for j in range(1,5):
            x1=x+j*.64
            scene.line(d,cam,[(x1,.075,18.43),(x1,.239,18.43)],"#6f686a",1)
            scene.line(d,cam,[(x1+.24,.398,18.43),(x1+.24,.56,18.43)],"#766a68",1)

def turf(image,cam,cast):
    picture=base_shadows(image,cam,cast)
    # Fine world-space turf texture. The existing field warp supplies the color
    # and stripes. This second layer retains blade texture close to the camera.
    first_row=max(0,round(H*.42))
    px=DETAIL_X/cam.focal
    py=-DETAIL_Y[first_row:]/cam.focal
    ray_y=cam.forward[1]+px*cam.right[1]+py*cam.up[1]
    distance=np.divide(-cam.origin[1],ray_y,out=np.zeros_like(ray_y),where=ray_y<-.009)
    within=(distance>0)&(distance<7.4)
    if np.any(within):
        wx=cam.origin[0]+distance*(cam.forward[0]+px*cam.right[0]+py*cam.up[0])
        wz=cam.origin[2]+distance*(cam.forward[2]+px*cam.right[2]+py*cam.up[2])
        mapx=np.float32(wx*265)
        mapy=np.float32(wz*265)
        fine=cv2.remap(TURF_DETAIL,mapx,mapy,cv2.INTER_LINEAR,borderMode=cv2.BORDER_WRAP)
        gain=np.clip((7.4-distance)/5.2,0,1)*within
        block=np.asarray(picture.crop((0,first_row,W,H)),dtype=np.float32)
        colored=fine*gain*.76
        for i,k in enumerate((.75,.92,.69)):
            block[:,:,i]+=colored*k
        picture.paste(Image.fromarray(np.uint8(np.clip(block,0,255))),(0,first_row))
    ground_mask=((BLADES[:,0]-cam.origin[0])**2+(BLADES[:,2]-cam.origin[2])**2)<3.55**2
    close=BLADES[ground_mask]
    if not len(close):
        return picture
    root,depth=cam.project(close)
    top,_=cam.project(BLADE_TIPS[ground_mask])
    valid=np.flatnonzero((depth>.5)&(depth<4.4)&(root[:,0]>2)&(root[:,0]<W-2)&
                         (root[:,1]>H*.42)&(root[:,1]<H-2))
    d=ImageDraw.Draw(picture)
    for i in valid[np.argsort(depth[valid])[::-1]]:
        a=tuple(np.int32(root[i]))
        b=tuple(np.int32(top[i]))
        if a==b:continue
        r,g,b0=picture.getpixel(a)
        if g<r*.86 or g<b0:continue
        bright=(i%7==0)
        tint=(min(255,r+(17 if bright else 3)),min(255,g+(21 if bright else 9)),min(255,b0+3))
        d.line([a,b],fill=tint,width=max(1,round(S*.77)))
    return picture

def net(d,cam,t):
    if not 28.94<=t<29.7:
        base_goal(d,cam,t)
        return
    strike=max(0.,t-29.05)
    force=(.30*math.sin(strike*29)*math.exp(-strike*4.5)) if t>=29.05 else 0.
    def rear(x,y):
        bend=force*math.exp(-.55*(x+1.52)**2-1.4*(y-.27)**2)
        return min(16.99,16.66-y*.131+bend)
    for x in np.linspace(-3.66,3.66,28):
        points=[(x,y,rear(x,y)) for y in np.linspace(0,2.23,12)]
        points.append((x,2.44,15.03))
        scene.line(d,cam,points,"#e2d5b9",1)
    for y in np.linspace(.03,2.23,13):
        scene.line(d,cam,[(x,y,rear(x,y)) for x in np.linspace(-3.66,3.66,22)],"#c4b991",1)
        for x in (-3.66,3.66):
            scene.line(d,cam,[(x,y,15.03),(x,y,rear(x,y))],"#d7cdb5",1)
    for x in (-3.66,3.66):
        scene.line(d,cam,[(x,0,15.03),(x,2.45,15.03)],"#fff1d7",5)
    scene.line(d,cam,[(-3.66,2.45,15.03),(3.66,2.45,15.03)],"#fff1d7",5)

def dusk_lookup(r,g,b):
    l=.24*r+.67*g+.09*b
    green=max(0,g-max(r,b)-.035)
    sky=max(0,b-r-.10)
    gain=1-green*.40-sky*.24
    glow=max(0,(l-.31))*.11
    shadow=max(0,.45-l)*.054
    return (max(0,min(1,l+(r-l)*gain+glow+.023)),
            max(0,min(1,l+(g-l)*gain+glow*.36)),
            max(0,min(1,l+(b-l)*gain+shadow-glow*.38)))

DUSK_FILTER=ImageFilter.Color3DLUT.generate(17,dusk_lookup)
HORIZON_LENS=Image.fromarray(np.uint8(np.clip((H*.67-np.arange(H))/(H*.38),0,1)*150)[:,None]).resize((W,H))
WARM_WASH=Image.new("RGB",(W,H),"#efb97b")

def picture_backdrop(image,cam,shot,t):
    tinted=image.filter(DUSK_FILTER)
    if shot in ("rolling_ball","tap","arrival","goalcam","keeper_after","the_line"):
        soft=tinted.filter(ImageFilter.GaussianBlur(1.52*S))
        tinted=Image.composite(soft,tinted,HORIZON_LENS)
    # A small warm bounce from the lit terrace tones down the cold digital blue.
    return Image.blend(tinted,WARM_WASH,.038)

def frame(t,cues):
    if t<2.1:
        return plate("boot",t,cues)
    if 2.1<=t<3.6 or 7.4<=t<9.5:
        return plate("goal",t,cues)
    if 9.5<=t<11.4:
        return plate("boots",t,cues)
    if 11.4<=t<13.75:
        return plate("runner",t,cues)
    if 3.6<=t<5.12:
        return plate("tunnel",t,cues)
    if 5.12<=t<6.57:
        return plate("terrace",t,cues)
    if t>=36.0:
        return plate("celebration",t,cues)
    return base_draw(t,cues)

def draw_sheet(cues,path):
    times=[.17,.96,2.8,4.4,5.9,7.1,8.9,10.6,13.9,16.75,18.25,20.2,
           22.7,24.1,26.75,28.55,29.4,30.45,33.8,37.8]
    sheet=Image.new("RGB",(900,1124),"#1c2431")
    draw=ImageDraw.Draw(sheet)
    for i,t in enumerate(times):
        pic=frame(t,cues)
        pic.thumbnail((178,252),Image.Resampling.LANCZOS)
        x,y=i%5*180,i//5*281
        sheet.paste(pic,(x+(180-pic.width)//2,y))
        draw.text((x+9,y+253),f"{t:05.2f}s",fill="#fff1d5")
    sheet.save(path,quality=91)

def main():
    scene.look=look
    scene.character=character
    scene.ball=ball
    scene.draw_stadium=stadium
    scene.cast_stadium_shadows=turf
    scene.SKY=np.asarray(SKY_ASSET)
    scene.goal=net
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--sheet",action="store_true")
    p.add_argument("--preview",action="store_true")
    p.add_argument("--filmic",action="store_true")
    p.add_argument("--start",type=float,default=0.)
    p.add_argument("--end",type=float,default=40.)
    a=p.parse_args()
    if a.filmic:
        scene.PICTURE_BACKDROP=picture_backdrop
    cues=json.loads((HERE/"captions_directed.json").read_text(encoding="utf-8"))
    if a.sheet:
        draw_sheet(cues,a.output);return
    fps=15 if a.preview else 30
    ff=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
        "-s",f"{W}x{H}","-framerate",str(fps),"-i","-","-an","-vf",
        "scale=1080:1920:flags=lanczos" if not a.preview else "scale=480:854:flags=lanczos",
        "-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p","-movflags","+faststart",str(a.output)]
    proc=subprocess.Popen(ff,stdin=subprocess.PIPE)
    with proc.stdin as stream:
        for i in range(round(a.start*fps),round(a.end*fps)):
            stream.write(frame(i/fps,cues).tobytes())
            if i%(fps*5)==0: print(f"Rendered {i/fps:.0f}/{a.end:g} s",flush=True)
    if proc.wait():raise RuntimeError("FFmpeg render failed")
    print(a.output.resolve(),flush=True)

if __name__=="__main__":
    main()
