"""Animate Antonin Panenka's decisive kick with the football stadium rig."""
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

KICK = 20.45
GOAL = 21.74
READ = [
    (.10, 1.85, "One kick for the title.", .98),
    (2.03, 4.26, "And he barely hits it.", .93),
    (4.55, 7.30, "Belgrade. The nineteen seventy-six Euro final.", 1.02),
    (7.50, 11.12, "Czechoslovakia can win the shootout with this kick.", 1.0),
    (11.32, 14.20, "Antonin Panenka takes a long run-up.", 1.0),
    (14.40, 17.72, "In goal, Sepp Maier waits for the strike.", .98),
    (17.95, 20.35, "Then Maier dives to his left.", 1.02),
    (20.66, 23.75, "But the ball floats right down the middle.", .93),
    (24.06, 27.13, "Watch the goalkeeper in the replay.", .95),
    (27.34, 30.88, "He's already going sideways when the ball lifts.", .99),
    (31.15, 34.76, "Five-three on penalties. Czechoslovakia wins the title.", 1.03),
    (35.09, 37.25, "And that little chip?", .94),
    (37.49, 39.75, "We still call it a Panenka.", .95),
]

# Each camera has a start and end position, a focal length, and a target.
CAMERAS = {
    "lace": ((1.65,.42,2.52),(1.25,.37,2.75),(.0,.34,4.0),490),
    "face": ((2.4,1.48,3.05),(2.18,1.41,3.40),(-.15,1.2,1.1),605),
    "wide": ((-11,4.2,-3),(-8.7,3.55,-3.7),(0,1,8.8),460),
    "goal_ready": ((-3.2,1.67,11.4),(-2.75,1.49,11.55),(0,.92,15),480),
    "stride": ((6.2,1.57,-.2),(5,1.35,1.9),(-.45,.79,1.4),485),
    "approach": ((4.8,.94,3.0),(3.42,.72,3.78),(0,.7,3),505),
    "duel": ((-4.7,2.01,1.3),(-3.5,1.66,2.5),(0,.86,10.8),590),
    "chip": ((5.6,1.75,6.85),(4.7,1.6,9.2),(.12,1.15,9.25),465),
    "payoff": ((-4.5,1.75,14.45),(-3.62,1.67,14.1),(0,.75,15.52),415),
    "replay": ((-2.75,2.65,1.0),(-1.7,2.3,2.35),(.68,1.25,13.7),540),
    "victory": ((3.55,1.85,8.7),(2.95,1.58,8.15),(.25,1.1,5.65),460),
    "final": ((-3.5,1.25,9.4),(-2.75,1.45,9.2),(.2,1.14,5.65),485),
}
scene.SHOTS = (
    (0,2.05,"lace"), (2.05,4.5,"face"), (4.5,8.6,"wide"),
    (8.6,11.3,"goal_ready"), (11.3,14.38,"stride"), (14.38,17.72,"duel"), (17.72,20.42,"approach"),
    (20.42,22.18,"chip"), (22.18,24,"payoff"), (24,31.10,"replay"),
    (31.10,35.05,"victory"), (35.05,40,"final"),
)
CLK = 0.0

def visual_time(t, shot):
    if shot == "replay":
        return 19.25 + (t-24)*.39
    return t

def cast(t, shot):
    t = visual_time(t, shot)
    taker = scene.track(t, [(0,(-.8,.45)),(14.5,(-.8,.45)),(18.0,(-.58,1.55)),
                            (20.42,(-.16,3.64)),(21.15,(.12,4.65)),(24,(.14,5.65)),(40,(.14,5.65))])
    keeper = scene.track(t, [(0,(0,14.83)),(20.39,(0,14.83)),(20.94,(2.32,14.71)),
                             (21.33,(2.72,14.73)),(31,(2.72,14.73)),(35,(2.35,14.2))])
    if shot in ("victory","final"):
        return [(taker,"taker")]
    return [(taker,"taker"),(keeper,"keeper")]

def ball_position(t):
    shot = next(name for a,b,name in scene.SHOTS if a<=CLK<b)
    t = visual_time(t, shot)
    u = scene.transition(t,KICK,GOAL)
    if t <= GOAL:
        return np.array((.11*u,.123+1.85*4*u*(1-u)+.54*u,4+11.18*u))
    v = scene.ease(t,GOAL,22.20)
    return np.array((.11+.19*v,.663*(1-v)+.123*v,15.18+1.01*v))

def look(shot,u):
    a,b,target,focal=CAMERAS[shot]
    eye=scene.mix(np.array(a),np.array(b),scene.smooth(u))
    if shot in ("chip","replay"):
        x,y,z=ball_position(CLK)
        influence=.70 if shot=="chip" else .20
        target=scene.mix(np.array(target),np.array((x,y,z)),influence)
    return scene.Camera(tuple(eye),tuple(target),focal*scene.SCALE)

def actor(draw,cam,x,z,role,t,shot,ball,velocity):
    t=visual_time(t,shot)
    if role=="keeper":
        tilt=scene.ease(t,20.39,20.86)*(1-scene.ease(t,31.13,34.5))
        if tilt>.035:
            point,depth=cam.project([(x,0,z)])
            if depth[0] < .42:
                return
            scale=min(380*scene.SCALE,cam.focal/depth[0])
            size=max(32,int(scale*4.5))
            center=size/2
            tile=Image.new("RGBA",(size,size))
            picture.character(ImageDraw.Draw(tile),cam,x,z,role,t,"keeper",ball,velocity,
                              image_pose=(center,center,scale),image_gaze=-.55)
            side=(cam.project([(x+.2,0,z)])[0][0,0]-point[0,0])
            tile=tile.rotate((-1 if side>=0 else 1)*76*tilt,resample=Image.Resampling.BICUBIC)
            draw._image.paste(tile,(round(point[0,0]-center),round(point[0,1]-center-scale*.23*tilt)),tile)
            return
        role_shot="keeper"
    elif shot in ("victory","final"):
        role_shot="celebrate"
        t=max(36.02,t)
    elif abs(t-KICK)<.34:
        role_shot="tap"
        t=16.72+t-KICK
    else:
        role_shot=shot
    picture.character(draw,cam,x,z,role,t,role_shot,ball,velocity)

def box_text(draw,text,y,font,fill="#fff1d7"):
    draw.text((scene.W/2,scene.H*y),text,font=font,anchor="mm",fill=fill,stroke_width=round(3*scene.SCALE),stroke_fill="#252036")

def frame(t,cues):
    global CLK
    CLK=t
    image=scene.draw_frame(t,cues)
    d=ImageDraw.Draw(image)
    if t<2.03:
        box_text(d,"ONE KICK FOR THE TITLE",.248,scene.LABEL_FONT)
    elif 4.5<=t<8.6:
        box_text(d,"BELGRADE  |  EURO 1976",.243,scene.LABEL_FONT)
    elif 24<=t<31.10:
        box_text(d,"SLOW MOTION",.242,scene.LABEL_FONT,"#ffd584")
    elif 31.10<=t<35.05:
        box_text(d,"5–3 ON PENALTIES",.252,scene.TITLE_FONT)
    elif t>=37.48:
        box_text(d,"THE PANENKA",.253,scene.TITLE_FONT)
    return image

def caption_cues():
    cues=[]
    for start,end,line,_ in READ:
        words=line.split()
        weights=[max(2,len(word)) for word in words]
        boundaries=np.r_[0,np.cumsum(weights)/sum(weights)]*(end-start)+start
        for i in range(0,len(words),3):
            cues.append((boundaries[i],boundaries[min(i+3,len(words))]," ".join(words[i:i+3])))
    return cues

def run(*args):
    subprocess.run(args,check=True)

def init():
    scene.look,scene.build_cast,scene.ball_position=look,cast,ball_position
    scene.character,scene.ball=actor,picture.ball
    scene.draw_stadium,scene.cast_stadium_shadows=picture.stadium,picture.turf
    scene.SKY=np.asarray(picture.SKY_ASSET)
    scene.PICTURE_BACKDROP=picture.picture_backdrop
    scene.goal=lambda draw,cam,t: picture.net(draw,cam,29.05+t-GOAL)

def main(output):
    init()
    cues=caption_cues()
    if output.endswith(".jpg"):
        sheet=Image.new("RGB",(1000,720))
        for i,t in enumerate([.4,2.6,6,10,13,17,20.7,21.53,22.6,28.9,32.5,38]):
            image=frame(t,cues)
            image.thumbnail((160,350))
            sheet.paste(image,(i%6*165,i//6*355))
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
        for old,new in [("28.27","20.45"),("29.05","21.74"),("29.0","21.7"),("28.9","21.6"),("29.24","21.93")]:
            fx_script=fx_script.replace(old,new)
        a=fx_script.index("for at,strength,pan")
        b=fx_script.index("x=np.arange(round(.45*RATE))")
        impacts = "for at in [15.88,16.64,17.32,18.0,18.61,19.27,19.82,20.22]:\n    impact(at,.066,-.23)\nimpact(20.45,.20,-.05)\nimpact(21.74,.13,0)\n"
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
                    stream.write(frame(i/30,cues).tobytes())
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
