"""Projected football character rig with independent hip, knee and ankle control."""
import math
import numpy as np


def draw_player(d, cam, x, z, role, t, shot, velocity):
    """Draw a shaded player with match kit and a left-foot strike pose."""
    runner = role == "taker"
    keeper = role == "keeper"
    defender = not runner and not keeper
    skin = "#9a5839" if runner else ("#d79673" if keeper else "#c28a66")
    skin_light = "#cc8b5b" if runner else "#e0ab86"
    shirt = "#e8be36" if runner else ("#394a42" if keeper else "#284c98")
    shirt_light = "#f9d64c" if runner else ("#557063" if keeper else "#4269b5")
    shorts = "#2453a1" if runner else ("#282935" if keeper else "#eee8d8")
    socks = "#e6e8da" if runner else ("#627b69" if keeper else "#be434a")
    trim = "#2d7553" if runner else "#d9c9af"
    ink = "#222333"
    gait = min(1.,np.linalg.norm(velocity)/1.0) if runner else 0.
    phase = (z+23.8)*7.0
    strike = max(0.,1.-abs(t-22.15)/.34) if runner else 0.
    recoil = max(0.,1.-abs(t-22.43)/.33) if runner else 0.
    wall_brace = max(0.,1.-abs(t-22.98)/.46) if defender else 0.
    lift = .034*math.sin(phase*2)*gait + .11*wall_brace
    tilt = .20*gait+.15*recoil if runner else -.015
    glance = (1-math.exp(-max(0,t-26.5)*4)) if keeper else 0.
    blindside = cam.origin[2] < z
    # The shooter faces the goal, the wall and keeper face the shooter.
    forward = 1 if runner else -1
    rear_view = blindside if runner else not blindside
    def point(v):
        a,b,c=v
        return (x+a,b,z+forward*c)
    def coords(points):
        pts,dep=cam.project([point(p) for p in points])
        if np.min(dep)<.28:
            return None
        return [tuple(q) for q in pts]
    _,dep=cam.project([(x,0,z)])
    if dep[0]<.45:
        return
    unit=cam.focal/dep[0]
    def limb(points,w,col):
        xy=coords(points)
        if xy is None:
            return
        width=max(1,round(w*unit))
        d.line(xy,fill=col,width=width,joint="curve")
        rad=width/2
        for px,py in (xy[0],xy[-1]):
            d.ellipse((px-rad,py-rad,px+rad,py+rad),fill=col)
    def poly(points,col):
        xy=coords(points)
        if xy:
            d.polygon(xy,fill=col)
    def oval(center,rx,ry,col,outline=None):
        xy=coords([center])
        if not xy:
            return
        px,py=xy[0]
        d.ellipse((px-rx*unit,py-ry*unit,px+rx*unit,py+ry*unit),fill=col,outline=outline,width=max(1,round(.013*unit)))
    for side in (-1,1):
        angle=phase+(math.pi if side<0 else 0)
        stride=.39*gait*math.sin(angle)
        foot_y=.063+.24*gait*max(0,math.cos(angle))+.13*wall_brace
        foot_z=stride
        plant = max(0.,1.-abs(t-22.15)/.27) if runner else 0.
        if side<0 and strike:
            foot_z=(1-strike)*foot_z+strike*.29
            foot_y=(1-strike)*foot_y+strike*.105
        elif side>0 and plant:
            foot_z=(1-plant)*foot_z+plant*.04
            foot_y=(1-plant)*foot_y+plant*.056
        knee=(side*.095,max(.43,.47+.32*foot_y),.5*foot_z+.085)
        hip=(side*.103,.87+lift,0)
        ankle=(side*.12,foot_y,foot_z)
        limb([hip,knee],.158,ink);limb([hip,knee],.135,skin)
        limb([knee,ankle],.104,ink);limb([knee,ankle],.087,socks)
        limb([ankle,(ankle[0],max(.041,foot_y-.015),foot_z+.143)],.095,"#212330")
        limb([ankle,(ankle[0],max(.058,foot_y),foot_z+.132)],.026,"#777786")
        limb([hip,(side*.102,.70+lift,.025)],.183,shorts)
    shoulders=1.36+lift
    waist=.88+lift
    def torso(a,b):
        return (a,b,tilt*(b-waist))
    # A rounded cross-section keeps the jersey visible in a side-on shot.
    faces=[]
    ring=np.linspace(0,2*math.pi,13)
    for angle,next_angle in zip(ring,ring[1:]):
        points=[]
        for theta,y,half,depth in [(angle,shoulders,.203,.111),
                                  (next_angle,shoulders,.203,.111),
                                  (next_angle,waist,.140,.084),
                                  (angle,waist,.140,.084)]:
            points.append((half*math.cos(theta),y,tilt*(y-waist)+depth*math.sin(theta)))
        world=np.asarray([point(v) for v in points])
        distance=np.mean((world-cam.origin)@cam.forward)
        highlight=.45*(1+math.cos((angle+next_angle)*.5-2.0))
        color=tuple(round(int(shirt[k:k+2],16)*(1-highlight)+int(shirt_light[k:k+2],16)*highlight)
                    for k in (1,3,5))
        faces.append((distance,points,color))
    for _,points,color in sorted(faces,key=lambda row:row[0],reverse=True):
        poly(points,color)
    collar=torso(0,shoulders-.02)
    oval((collar[0],collar[1],collar[2]+(.085 if not rear_view else -.085)),.076,.033,trim)
    if runner and rear_view and abs(cam.forward[2])>.40:
        badge=torso(0,1.12+lift)
        mark=coords([(badge[0],badge[1],badge[2]-.116)])
        if mark and unit>55:
            from PIL import ImageFont
            fontsize=max(8,round(unit*.20))
            d.text(mark[0],"6",font=ImageFont.load_default(size=fontsize),anchor="mm",fill=trim)
    for side in (-1,1):
        swing=.31*gait*math.sin(phase+side*math.pi/2)
        reach=.16-.07*glance if keeper else .09+.13*strike if runner else -.07
        shoulder=torso(side*.192,shoulders-.028)
        elbow=(side*(.245+reach*.45),1.055+lift+.115*gait,tilt*.22+swing)
        hand=(side*(.249+reach),.926+lift+.25*gait+.125*keeper,tilt*.37+1.15*swing+.10)
        limb([shoulder,elbow,hand],.098,ink)
        limb([shoulder,elbow,hand],.077,shirt if keeper else skin)
        limb([shoulder,tuple(.62*np.array(shoulder)+.38*np.array(elbow))],.123,shirt_light)
        oval(hand,.046 if not keeper else .072,.055,skin_light if not keeper else "#ddd6c0")
    neck=(0,shoulders+.052,tilt*.48)
    oval(neck,.072,.089,skin)
    head=(.075*glance,shoulders+.198,tilt*.62)
    oval(head,.124,.151,skin,ink)
    if rear_view:
        if not keeper:
            oval((0,head[1]+.015,head[2]),.123,.142,"#292631")
    else:
        oval((-.030,head[1]-.009,head[2]),.085,.124,skin_light)
        if not keeper:
            oval((-.005,head[1]+.083,head[2]),.116,.073,"#292631")
        if unit>60:
            for side in (-1,1):
                oval((side*.045+.10*glance,head[1]+.012,head[2]+.058),.015,.012,"#2d2528")
                limb([(side*.069,head[1]+.042,head[2]+.05),(side*.025,head[1]+.048,head[2]+.063)],.014,"#49332c")
            limb([(-.032,head[1]-.065,head[2]+.058),(.036,head[1]-.065,head[2]+.058)],.013,"#69443c")
