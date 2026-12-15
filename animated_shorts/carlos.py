"""Original animated reconstruction of the 1997 Roberto Carlos free kick."""
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
RIG = HERE / "penalty_pass"
sys.path.insert(0, str(RIG))
os.environ.setdefault("PASS_RENDER_SCALE", "1.5")
import picture_v2 as picture
import render as scene
from carlos_player import draw_player

READ = [
    (.12,2.32,"This free kick looks miles wide.",.95),
    (2.51,4.73,"Freeze it here. Would you dive?",1.02),
    (5.05,8.35,"Lyon, nineteen ninety-seven. Brazil against France.",1.03),
    (8.56,11.68,"Roberto Carlos has a free kick from thirty-five meters.",1.02),
    (11.90,14.76,"The wall blocks the direct route to goal.",.99),
    (15.04,17.69,"So he aims outside the far post.",.98),
    (18.04,20.60,"Watch the outside of his left boot.",1.0),
    (22.44,25.00,"It goes around the wall. Still wide.",1.0),
    (26.30,28.72,"Then it bends back inside the post.",.98),
    (29.36,32.39,"Fabien Barthez barely moves.",.97),
    (32.53,36.36,"The spin pushes the ball sideways through the air.",.99),
    (36.50,39.68,"Go back to the first frame. Would you dive now?",1.0),
]
SHOTS = (
    (0,2.5,"hook"),(2.5,5,"hook-net"),(5,8.5,"wide"),(8.5,11.9,"face"),
    (11.9,15,"wall"),(15,18,"aim"),(18,20.95,"run"),(20.95,22.30,"contact"),
    (22.30,26.75,"fly"),(26.75,28.8,"finish"),(28.8,32.5,"keeper"),
    (32.5,36.5,"diagram"),(36.5,40,"outro"),
)
scene.SHOTS = SHOTS
KICK=22.16
END=27.33
POS0=np.array((0.,.123,-20.))
CLOCK=0.
LINEUP=((-1.3,-9.8),(-.56,-9.8),(.18,-9.8),(.92,-9.8))
LOOKS={
 "wide":((-10,4.4,-25),(-8,3.1,-24),(0,1,-9),440),
 "face":((1.6,1.18,-21.2),(1.35,1.25,-21.15),(-.28,1.20,-23.8),620),
 "wall":((4.1,1.53,-14.9),(3.0,1.45,-14.2),(.1,.96,-9.9),480),
 "aim":((.8,1.53,-24),(.69,1.43,-22),(3.5,.95,12),635),
 "run":((-4.6,1.58,-23.1),(-3.4,1.31,-21.2),(-.25,.85,-22),435),
 "contact":((2.33,.57,-20.93),(1.95,.49,-20.88),(.0,.40,-20.15),480),
 "keeper":((-4.3,1.43,11.75),(-3.63,1.43,12.4),(0.33,1.15,14.8),560),
}

def show_t(t,shot):
    if shot=="hook":
        return 24.52+t*.75
    if shot=="hook-net":
        return min(26.31,26.08+(t-2.5)*.40)
    return t

def flight(t):
    u=scene.transition(t,KICK,END)
    if t>END:
        v=scene.ease(t,END,END+.65)
        return np.array((3.26-.43*v,1.05-.927*v,15+1.32*v))
    # Reconstruction uses stylised timing with a smooth late lateral bend.
    return POS0+np.array((10.05*u-6.79*u**2.78,3.12*math.sin(math.pi*u)+.927*u,35*u))

def ball_position(t):
    name=shot_at(CLOCK)[2]
    return flight(show_t(t,name))

def cast(t,shot):
    t=show_t(t,shot)
    kicker=scene.track(t,[(0,(-.28,-23.8)),(18.05,(-.28,-23.8)),(19.1,(-.43,-23.28)),
                          (21,(-.28,-21.4)),(22.12,(-.12,-20.22)),(22.8,(.12,-19.47)),(40,(.12,-19.47))])
    return [(kicker,"taker"),(np.array((.34,14.70)),"keeper")]+[
        (np.array(p),f"wall{i}") for i,p in enumerate(LINEUP)]

def shot_at(t):
    return next(row for row in SHOTS if row[0]<=t<row[1])

def look(shot,u):
    if shot in ("hook","hook-net","fly","finish"):
        bx,by,bz=ball_position(CLOCK)
        if shot == "hook-net":
            eye=(9.5-.7*u,3.55,bz-7.2-.3*u)
            target=(bx*.70+1.31,by*.57+.71,bz+3.38)
        elif shot=="finish":
            eye=(7.6-1.65*u,2.1-.32*u,8.4+2.04*u)
            target=(3.15,.96,14.83)
        elif shot=="hook":
            eye=(7.1,2.88,bz-6.4)
            target=(bx*.82+.53,by*.83+.32,bz+1.2)
        else:
            eye=(7.2+.3*u,2.5+.42*u,bz-8.8)
            target=(bx*.91,by*.77+.38,bz+2.4)
        return scene.Camera(eye,target,465*scene.SCALE)
    a,b,target,focal=LOOKS[shot]
    return scene.Camera(tuple(scene.mix(np.array(a),np.array(b),scene.smooth(u))),target,focal*scene.SCALE)

def actor(draw,cam,x,z,role,t,shot,ball,velocity):
    draw_player(draw,cam,x,z,role,show_t(t,shot),shot,velocity,scene.SCALE)

W,H=scene.W,scene.H
S=scene.SCALE
F_BIG=scene.mini_font(34)
F_LABEL=scene.mini_font(16)
F_SMALL=scene.mini_font(13)
F_CAP=scene.mini_font(25)
INK="#111a27"
GOLD="#ffde78"
WHITE="#f6f2e7"
TEAL="#6ef0ca"

def title(d,txt,y,font=F_BIG,fill=WHITE):
    d.text((W*.5,H*y),txt,anchor="mm",font=font,fill=fill,stroke_width=round(S*2),stroke_fill=INK)

def caption(d,txt):
    if not txt:
        return
    cx,cy=W*.5,H*.715
    l,t,r,b=d.textbbox((cx,cy),txt,font=F_CAP,anchor="mm")
    d.rounded_rectangle((l-10*S,t-7*S,r+10*S,b+7*S),radius=8*S,fill=INK)
    d.text((cx,cy),txt,font=F_CAP,anchor="mm",fill=WHITE)

def tactical(t,shot):
    im=Image.new("RGB",(W,H),"#101923")
    d=ImageDraw.Draw(im)
    x0,x1=W*.135,W*.865
    y0,y1=H*.245,H*.666
    for i in range(10):
        a=y0+(y1-y0)*i/10
        b=y0+(y1-y0)*(i+1)/10
        d.rectangle((x0,a,x1,b),fill=("#16493e" if i%2 else "#194f43"))
    d.rectangle((x0,y0,x1,y1),outline="#82a99b",width=round(S))
    def xy(x,z):
        return (W*(.5+x*.041),y1-(y1-y0)*(z+20)/35)
    left,top=xy(-6,15)
    right,bottom=xy(6,9)
    d.rectangle((left,top,right,bottom),outline="#82a99b",width=round(S))
    g1,g2=xy(-3.66,15),xy(3.66,15)
    d.line([g1,g2],fill=WHITE,width=round(5*S))
    for x,z in LINEUP:
        a,b=xy(x,z)
        d.ellipse((a-3*S,b-3*S,a+3*S,b+3*S),fill="#88afdf")
    u=scene.ease(t,32.65,35.65) if shot=="diagram" else scene.ease(t,36.58,39.12)
    for i in range(0,17,2):
        a,b=i/17,(i+1)/17
        d.line([xy(10.05*a,35*a-20),xy(10.05*b,35*b-20)],fill="#e5a192",width=round(2*S))
    route=[xy(*flight(KICK+(END-KICK)*v)[[0,2]]) for v in np.linspace(0,u,95)]
    d.line(route,fill="#28665a",width=round(9*S))
    d.line(route,fill=TEAL,width=round(4*S))
    if u>.98:
        g=xy(3.26,15)
        d.ellipse((g[0]-8*S,g[1]-8*S,g[0]+8*S,g[1]+8*S),outline=GOLD,width=round(2*S))
        title(d,"INSIDE THE POST",.285,F_SMALL,GOLD)
    a,b=route[-1]
    d.ellipse((a-4*S,b-4*S,a+4*S,b+4*S),fill=WHITE)
    title(d,"THE BEND",.170,F_BIG,GOLD)
    title(d,"INITIAL DIRECTION",.208,F_SMALL,"#e5a192")
    return im

def cues():
    out=[]
    for a,b,line,_ in READ:
        words=line.split()
        weights=[len(w)+2 for w in words]
        ticks=np.r_[0,np.cumsum(weights)/sum(weights)]*(b-a)+a
        for i in range(0,len(words),3):
            out.append((ticks[i],ticks[min(i+3,len(words))]," ".join(words[i:i+3])))
    return out

def frame(t,subs):
    global CLOCK
    CLOCK=t
    a,b,shot=shot_at(t)
    if shot in ("diagram","outro"):
        image=tactical(t,shot)
    else:
        image=scene.draw_frame(t,[])
    d=ImageDraw.Draw(image)
    if shot in ("hook","hook-net","fly"):
        camera=look(shot,(t-a)/(b-a))
        visual=show_t(t,shot)
        trail=[flight(visual-j*.038) for j in range(12,-1,-1)]
        coords,depths=camera.project(trail)
        for k in range(len(coords)-4):
            if min(depths[k:k+2])>.6:
                d.line([tuple(coords[k]),tuple(coords[k+1])],fill=("#5f887f" if k<4 else "#aadaac"),
                       width=max(1,round((1+k*.08)*S)))
        if shot=="hook-net":
            point=coords[-1]
            radius=(17+2*math.sin(t*5))*S
            for start in (13,103,193,283):
                d.arc((point[0]-radius,point[1]-radius,point[0]+radius,point[1]+radius),
                      start,start+54,fill=GOLD,width=max(1,round(S*1.5)))
    if shot=="hook":
        title(d,"GOING WIDE?",.20,F_BIG,GOLD)
    elif shot=="hook-net":
        title(d,"WOULD YOU DIVE?",.214,F_LABEL,GOLD)
    elif shot=="wide":
        title(d,"LYON  /  1997",.21,F_BIG)
        title(d,"FRANCE  vs  BRAZIL",.252,F_LABEL,GOLD)
    elif shot=="face":
        title(d,"ROBERTO CARLOS",.218,F_LABEL,GOLD)
    elif shot=="aim":
        title(d,"35 METERS",.21,F_BIG,GOLD)
    elif shot=="finish" and t>27.28:
        hit=scene.ease(t,27.28,27.60)
        title(d,"INSIDE THE POST",.196+.012*(1-hit),F_LABEL,GOLD)
    elif shot=="keeper":
        title(d,"FABIEN BARTHEZ",.20,F_LABEL)
    active=next((word for begin,end,word in subs if begin<=t<end),"")
    caption(d,active)
    return image

def init():
    scene.look,scene.build_cast,scene.ball_position=look,cast,ball_position
    scene.character,scene.ball=actor,picture.ball
    scene.draw_stadium,scene.cast_stadium_shadows=picture.stadium,picture.turf
    scene.SKY=np.asarray(picture.SKY_ASSET)
    scene.PICTURE_BACKDROP=picture.picture_backdrop
    scene.goal=lambda d,cam,t: picture.net(d,cam,29.05+show_t(t,shot_at(CLOCK)[2])-END)

def run(*args):
    subprocess.run(args,check=True)

def main(output):
    init()
    subs=cues()
    if output.endswith(".jpg"):
        sheet=Image.new("RGB",(1000,585),"#131d28")
        for i,t in enumerate([.4,3.4,6.2,9.8,13.0,16.0,19.7,22.13,24.8,27.38,30.4,34.4]):
            image=frame(t,subs)
            image.thumbnail((160,350))
            sheet.paste(image,(i%6*165,i//6*292))
        sheet.save(output)
        return
    with TemporaryDirectory() as folder:
        folder=Path(folder)
        voice,effects,picture_file=[str(folder/x) for x in ("voice.wav","effects.wav","picture.mp4")]
        voice_script=(RIG/"neural_read.py").read_text(encoding="utf-8")
        voice_script=voice_script[:voice_script.index("READ = ")]+"READ = "+repr(READ)+"\n"+voice_script[voice_script.index("def ffmpeg"):]
        script=folder/"voice.py"
        script.write_text(voice_script,encoding="utf-8")
        run(sys.executable,str(script),voice)
        fx_script=(RIG/"effects.py").read_text(encoding="utf-8")
        for old,new in [("28.27","22.16"),("29.05","27.33"),("29.0","27.37"),("28.9","27.22"),("29.24","27.52")]:
            fx_script=fx_script.replace(old,new)
        a=fx_script.index("for at,strength,pan")
        b=fx_script.index("x=np.arange(round(.45*RATE))")
        impacts = "for at in [18.4,19.12,19.74,20.40,20.98,21.54,21.94]:\n    impact(at,.066,-.23)\nimpact(22.16,.20,-.05)\nimpact(27.33,.13,0)\n"
        fx_script=fx_script[:a]+impacts+fx_script[b:]
        script=folder/"effects.py"
        script.write_text(fx_script,encoding="utf-8")
        run(sys.executable,str(script),effects)
        cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",
             f"{scene.W}x{scene.H}","-r","30","-i","-","-vf","scale=1080:1920:flags=lanczos",
             "-c:v","libx264","-preset","veryfast","-crf","19","-pix_fmt","yuv420p",picture_file]
        with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
            with proc.stdin as stream:
                for i in range(1200):
                    stream.write(frame(i/30,subs).tobytes())
                    if i%150==0:
                        print(f"Rendered {i//30}/40 s",flush=True)
            if proc.wait():
                raise RuntimeError("FFmpeg picture render failed")
        mix=("[1:a]highpass=f=75,acompressor=threshold=0.11:ratio=2:attack=9:release=90:makeup=1.2,"
             "pan=stereo|c0=c0|c1=c0[v];[2:a]volume=0.38[bed];[v][bed]amix=inputs=2:duration=first:"
             "normalize=0,loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000[a]")
        run("ffmpeg","-v","error","-y","-i",picture_file,"-i",voice,"-i",effects,"-filter_complex",mix,
            "-map","0:v:0","-map","[a]","-c:v","copy","-c:a","aac","-b:a","256k","-movflags","+faststart",output)

if __name__=="__main__":
    main(sys.argv[1])
