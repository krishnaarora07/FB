"""Original animated reconstruction of the 1997 Roberto Carlos free kick."""
import math
import os
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
RIG = HERE / "penalty_pass"
sys.path.insert(0, str(RIG))
os.environ.setdefault("PASS_RENDER_SCALE", "2")
import picture_v2 as picture
import render as scene
from carlos_player import draw_player

READ = [
    (.12,2.32,"He aimed outside the goal.",.95),
    (2.51,4.73,"And somehow, he scored.",1.02),
    (5.05,8.35,"Lyon, nineteen ninety-seven. Brazil against France.",1.03),
    (8.56,11.68,"Roberto Carlos has a free kick from thirty-five meters.",1.02),
    (11.90,14.76,"The French wall blocks the direct route.",.99),
    (15.04,17.69,"He picks an ad board beyond the post.",.98),
    (18.04,20.60,"Watch the outside of his left boot.",1.0),
    (22.44,25.00,"Past the wall. Still going wide.",1.0),
    (26.30,28.72,"Then it bends back inside the post.",.98),
    (29.36,32.39,"Fabien Barthez barely moves.",.97),
    (32.53,36.36,"The spin pushes the ball sideways through the air.",.99),
    (36.50,39.68,"Go back to the first frame. Would you dive now?",1.0),
]
SHOTS = (
    (0,.57,"cold-strike"),(.57,2.5,"hook"),(2.5,5,"hook-net"),(5,8.5,"wide"),(8.5,11.9,"face"),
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
 "cold-strike":((2.0,.60,-20.86),(1.83,.56,-20.81),(0,.47,-20.15),530),
 "wide":((-10,4.4,-25),(-8,3.1,-24),(0,1,-9),440),
 "face":((1.6,1.18,-21.2),(1.35,1.25,-21.15),(-.28,1.20,-23.8),620),
 "wall":((4.1,1.53,-14.9),(3.0,1.45,-14.2),(.1,.96,-9.9),480),
 "aim":((.55,1.55,-24.65),(.48,1.48,-24.05),(3.9,1.15,12),550),
 "run":((-4.6,1.58,-23.1),(-3.4,1.31,-21.2),(-.25,.85,-22),435),
 "contact":((2.33,.57,-20.93),(1.95,.49,-20.88),(.0,.40,-20.15),480),
 "keeper":((-4.3,1.43,11.75),(-3.63,1.43,12.4),(0.33,1.15,14.8),560),
}

def show_t(t,shot):
    if shot=="cold-strike":
        return 21.91+.51*t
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

def animated_ball(draw,cam,x,y,z,t):
    t=show_t(t,shot_at(CLOCK)[2])
    center=np.array([x,y,z])
    points,depth=cam.project([center])
    if depth[0]<=.43:
        return
    radius=min(94*S,cam.focal*.14/depth[0])
    if radius<4.3:
        scene.ellipse(draw,points[0],(radius,radius),WHITE,INK,1)
        return
    scene.ellipse(draw,points[0],(radius,radius),"#857c79",INK,max(1,round(.08*radius)))
    angle=max(0,t-KICK)*15
    cs,sn=math.cos(angle),math.sin(angle)
    rotation=np.array([[cs,0,-sn],[0,1,0],[sn,0,cs]])
    toward=cam.origin-center
    for panel,normal,color in scene.FOOTBALL:
        n=normal@rotation
        if n@toward<=0:
            continue
        coords,_=cam.project(panel@rotation+center)
        path=[tuple(v) for v in coords]
        draw.polygon(path,fill=scene.shade(color,.77+.26*max(0,n@np.array([-.42,.80,-.42]))))
        draw.line(path+[path[0]],fill="#665c61",width=1)
    if 0<t-KICK<.22 and shot_at(CLOCK)[2]=="contact":
        elapsed=t-KICK
        for i in range(12):
            theta=.53*i
            coords,depth=cam.project([(.72*math.cos(theta)*elapsed,
                                      .02+.46*elapsed-1.9*elapsed**2,
                                      -20+.88*math.sin(theta)*elapsed)])
            if depth[0]>.43:
                radius=max(1,cam.focal/depth[0]*.009)
                scene.ellipse(draw,coords[0],(radius,radius*.75),"#a69d70")

def actor(draw,cam,x,z,role,t,shot,ball,velocity):
    draw_player(draw,cam,x,z,role,show_t(t,shot),shot,velocity)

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

def cues(actual_ends=None):
    out=[]
    for a,b,line,_ in READ:
        if actual_ends is not None:
            b=actual_ends[round(a,2)]
        words=line.split()
        weights=[1.2+len(re.findall(r"[aeiouy]+",w.lower()))*.63+len(w)*.09+
                 (.20 if w.endswith((",",".","?")) else 0) for w in words]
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
            radius=(20+2*math.sin(t*5))*S
            for start in (13,103,193,283):
                d.arc((point[0]-radius,point[1]-radius,point[0]+radius,point[1]+radius),
                      start,start+54,fill=GOLD,width=max(1,round(S*1.5)))
    if shot in ("cold-strike","hook"):
        title(d,"HE AIMED WIDE",.182,F_BIG,GOLD)
    if shot=="hook":
        camera=look(shot,(t-a)/(b-a))
        visual=show_t(t,shot)
        start=flight(visual)
        velocity=(flight(visual+.025)-start)/.025
        # The dotted line shows the direction a viewer sees at this instant.
        if velocity[2]>.1:
            vector=velocity*((15-start[2])/velocity[2])
            vector[1]=.1
            for i in range(2,14,2):
                q,dep=camera.project([start+vector*(i/15),start+vector*((i+.78)/15)])
                if min(dep)>.45:
                    d.line(list(map(tuple,q)),fill=GOLD,width=max(1,round(S)))
    elif shot=="hook-net":
        title(d,"HOW DID IT GO IN?",.214,F_LABEL,GOLD)
    elif shot=="wide":
        title(d,"LYON  /  1997",.21,F_BIG)
        title(d,"FRANCE  vs  BRAZIL",.252,F_LABEL,GOLD)
    elif shot=="face":
        title(d,"ROBERTO CARLOS",.218,F_LABEL,GOLD)
    elif shot=="aim":
        title(d,"35 METERS",.21,F_BIG,GOLD)
        if t>=15.20:
            camera=look(shot,(t-a)/(b-a))
            points,depth=camera.project([(9.4,.85,17.2)])
            px,py=points[0]
            if depth[0]>0 and .12*W<px<.86*W:
                span=(10+2*math.sin((t-15.2)*5))*S
                d.line([(px-span,py),(px,py-span),(px+span,py),(px,py+span),(px-span,py)],
                       fill=GOLD,width=max(1,round(S)))
                d.line([(px,py+span),(px,py+35*S)],fill=GOLD,width=max(1,round(S)))
                d.text((px,py+43*S),"AIM POINT",font=F_SMALL,anchor="mt",
                       fill=GOLD,stroke_width=round(2*S),stroke_fill=INK)
    elif shot=="finish" and t>27.28:
        hit=scene.ease(t,27.28,27.60)
        title(d,"INSIDE THE POST",.196+.012*(1-hit),F_LABEL,GOLD)
    elif shot=="contact" and t>=21.89:
        title(d,"OUTSIDE OF THE BOOT",.151,F_LABEL,GOLD)
    elif shot=="keeper":
        title(d,"FABIEN BARTHEZ",.20,F_LABEL)
    active=next((word for begin,end,word in subs if begin<=t<end),"")
    caption(d,active)
    return image

def stadium_with_board(draw,cam):
    picture.stadium(draw,cam)
    scene.poly(draw,cam,[(7.9,.04,17.2),(11,.04,17.2),(11,.98,17.2),(7.9,.98,17.2)],"#d79839")
    scene.poly(draw,cam,[(8.0,.79,17.195),(10.9,.79,17.195),(10.9,.9,17.195),(8.0,.9,17.195)],"#f5d48a")
    scene.line(draw,cam,[(8.21,.42,17.19),(10.7,.42,17.19)],"#805020",2)


def backdrop(image,cam,shot,t):
    graded=picture.picture_backdrop(image,cam,shot,t)
    if shot in ("face","contact","keeper","wall"):
        diffused=graded.filter(ImageFilter.GaussianBlur(1.7*S))
        return Image.composite(diffused,graded,picture.HORIZON_LENS)
    return graded


def init():
    scene.look,scene.build_cast,scene.ball_position=look,cast,ball_position
    scene.character,scene.ball=actor,animated_ball
    scene.draw_stadium,scene.cast_stadium_shadows=stadium_with_board,picture.turf
    scene.SKY=np.asarray(picture.SKY_ASSET)
    scene.PICTURE_BACKDROP=backdrop
    scene.goal=lambda d,cam,t: picture.net(d,cam,29.05+show_t(t,shot_at(CLOCK)[2])-END)

def run(*args):
    subprocess.run(args,check=True)

def enrich_effects(path):
    from scipy.io import wavfile
    from scipy.signal import butter, sosfilt
    rate,pcm=wavfile.read(path)
    data=pcm.astype(np.float64)/32768
    t=np.arange(len(data))/rate
    bed=np.zeros(len(t))
    for start,note,length,gain in [(0,55,4.6,.032),(5,49,7,.027),(12,55,8,.024),
                                   (18,65.4,4.2,.023),(28.8,55,8,.025),(35.5,73.4,4.4,.016)]:
        u=np.clip((t-start)/length,0,1)
        envelope=np.sin(math.pi*u)**1.7
        bed+=gain*envelope*(np.sin(2*math.pi*note*t)+.38*np.sin(2*math.pi*note*2.01*t))
    rng=np.random.default_rng(1997)
    swish=sosfilt(butter(2,[260,1900],fs=rate,btype="bandpass",output="sos"),rng.normal(0,1,len(t)))
    swish*=.083*np.exp(-((t-25.91)/.77)**2)+.046*np.exp(-((t-22.41)/.24)**2)
    spread=np.clip((t-22.2)/5,.12,.93)
    data[:,0]+=bed+swish*(1-spread)
    data[:,1]+=bed+swish*spread
    wavfile.write(path,rate,np.int16(np.clip(data,-.99,.99)*32767))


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
        result=subprocess.run([sys.executable,str(script),voice],check=True,
                              capture_output=True,text=True,encoding="utf-8",errors="replace")
        print(result.stdout,flush=True)
        ends={float(a):float(b) for a,b in re.findall(r"(?m)^(\d+\.\d+) to (\d+\.\d+) \|",result.stdout)}
        subs=cues(ends)
        fx_script=(RIG/"effects.py").read_text(encoding="utf-8")
        for old,new in [("28.27","22.16"),("29.05","27.33"),("29.0","27.37"),("28.9","27.22"),("29.24","27.52")]:
            fx_script=fx_script.replace(old,new)
        a=fx_script.index("for at,strength,pan")
        b=fx_script.index("x=np.arange(round(.45*RATE))")
        impacts = "impact(.45,.16,-.12)\nfor at in [18.4,19.12,19.74,20.40,20.98,21.54,21.94]:\n    impact(at,.066,-.23)\nimpact(22.16,.20,-.05)\nimpact(27.33,.13,0)\n"
        fx_script=fx_script[:a]+impacts+fx_script[b:]
        script=folder/"effects.py"
        script.write_text(fx_script,encoding="utf-8")
        run(sys.executable,str(script),effects)
        enrich_effects(effects)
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
