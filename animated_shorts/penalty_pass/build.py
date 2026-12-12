"""Generate the original 40-second Penalty Pass episode."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent

def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)

def main(output):
    with TemporaryDirectory() as folder:
        work = Path(folder)
        picture, voice, effects = [str(work / name) for name in ("picture.mp4", "voice.wav", "effects.wav")]
        run(sys.executable, str(HERE / "neural_read.py"), voice)
        run(sys.executable, str(HERE / "effects.py"), effects)
        run(sys.executable, str(HERE / "picture_v2.py"), "--output", picture, "--filmic",
            env={**os.environ, "PASS_RENDER_SCALE": "2"})
        mix = ("[1:a]highpass=f=75,equalizer=f=230:t=q:w=1:g=-1.3,"
               "acompressor=threshold=0.11:ratio=2:attack=9:release=90:makeup=1.2,"
               "pan=stereo|c0=c0|c1=c0[v];[2:a]volume=0.46[bed];"
               "[v][bed]amix=inputs=2:duration=first:normalize=0,"
               "loudnorm=I=-16:TP=-1.5:LRA=8,aresample=48000[mix]")
        run("ffmpeg", "-v", "error", "-y", "-i", picture, "-i", voice, "-i", effects,
            "-filter_complex", mix, "-map", "0:v:0", "-map", "[mix]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", output)

if __name__ == "__main__":
    main(sys.argv[1])
