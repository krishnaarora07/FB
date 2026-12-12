"""Generate the original stadium ambience and timed football effects."""
from pathlib import Path
import sys
import wave

import numpy as np

HERE = Path(__file__).resolve().parent
RATE = 48000
DURATION = 40
performance = True
audio = np.zeros((DURATION * RATE, 2), dtype=np.float32)
def write_audio(at, values, pan=0):
    start=max(0,round(at*RATE))
    count=min(len(values),len(audio)-start)
    if count>0:
        audio[start:start+count,0]+=values[:count]*(1-.32*max(0,pan))
        audio[start:start+count,1]+=values[:count]*(1+.32*min(0,pan))

rng=np.random.default_rng(451)
t=np.arange(len(audio),dtype=np.float32)/RATE
def noise_at(hz,seed):
    local=np.random.default_rng(seed)
    jitter=local.normal(0,1,mathceil(DURATION*hz)+2)
    return np.interp(t*hz,np.arange(len(jitter)),jitter)
def mathceil(x): return int(np.ceil(x))

roar=noise_at(105,3)*.012+noise_at(290,22)*.007+noise_at(800,31)*.004
lift=np.exp(-.57*np.maximum(t-29.0,0))*(t>=29.0)
chatter=(.6+.4*np.sin(2*np.pi*.63*t))*(.9+.1*np.sin(2*np.pi*.27*t))
for ch in range(2):
    audio[:,ch]+=roar*(.82+lift*2.40)*chatter
    audio[:,ch]+=noise_at(6200,ch+88)*.0027
    audio[:,ch]+=(np.sin(2*np.pi*55*t+ch*.21)*.0025 + np.sin(2*np.pi*82.4*t)*.0015)

def impact(at,intensity,pan):
    x=np.arange(round(.22*RATE))/RATE
    hit=(np.sin(2*np.pi*(95*x-71*x*x))*np.exp(-27*x)+rng.normal(0,.25,len(x))*np.exp(-80*x))*intensity
    write_audio(at,hit,pan)

for at,strength,pan in [(0.06,.13,0),(16.71,.24,-.2),(19.15,.14,.48),(24.01,.21,.42),
                         (28.27,.25,-.27),(29.05,.18,-.58),(31.22,.08,0)]:
    impact(at,strength,pan)
for at in [18.04,18.38,18.76,19.21,19.57,20.02,20.49,21.15,21.58,22.0,22.48,23.02,25.0,25.38,26.0,26.42,27.24]:
    impact(at,.059,.34 if at<24 else -.3)
x=np.arange(round(.45*RATE))/RATE
wind=np.sin(2*np.pi*(1790*x+140*x*x))*.043
wind*=np.sin(np.pi*x/.45)**1.5
write_audio(14.72,wind,-.14)
if performance:
    # Diegetic movement accents. A low rumble and airy bursts separate the
    # cut into the goal from the more restrained build-up.
    for offset,gain,pan in [(2.1,.035,-.37),(9.51,.032,.38),(17.92,.055,.2),(28.95,.095,-.28)]:
        seconds=.27
        x=np.arange(round(seconds*RATE))/RATE
        burst=np.interp(x*220,np.arange(round(seconds*220)+2),rng.normal(0,1,round(seconds*220)+2))
        write_audio(offset-.07,burst*np.sin(np.pi*x/seconds)**2*gain,pan)
    excite=np.clip((t-28.9)/.3,0,1)*np.exp(-.37*np.maximum(t-29.24,0))
    for ch in range(2):
        ripple=noise_at(1700,215+ch)*.006+noise_at(370,370+ch)*.016
        for j,freq in enumerate([207.0,233.0,259.,314.,333.,401.,455.]):
            ripple+=.0018*np.sin(2*np.pi*(freq*t+2.9*np.sin(t*(1.1+j*.17))))*(.60+.40*np.sin(t*(4.7+j)))
        audio[:,ch]+=excite*ripple
fade=np.clip(t/.11,0,1)*np.clip((DURATION-t)/.20,0,1)
audio*=fade[:,None]
suffix="_effects_only"
with wave.open(sys.argv[1],"wb") as out:
    out.setparams((2,2,RATE,0,"NONE","not compressed"))
    out.writeframes(np.int16(np.clip(audio,-.98,.98)*32767).tobytes())
