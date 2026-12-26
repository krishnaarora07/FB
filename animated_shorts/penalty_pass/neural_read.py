from pathlib import Path
import os
import subprocess
import sys
import numpy as np
from scipy.io import wavfile
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent
ASSETS = Path(os.environ.get('ANIMATED_VOICE_MODELS', HERE / 'neural'))
RATE = 48000
READ = [
    (.10, 1.75, 'He passed a penalty?', .99),
    (1.91, 3.52, 'And somehow, it worked.', .96),
    (3.72, 5.81, 'Amsterdam. Nineteen eighty-two.', .97),
    (5.86, 7.30, 'Yohan Kroyf steps up.', 1.04),
    (7.52, 10.12, 'The keeper squares up for a shot.', .99),
    (10.22, 11.35, 'Watch his feet.', .95),
    (11.50, 14.76, 'Off to the side, Yesper Olsen waits behind the line.', 1.02),
    (15.42, 16.98, 'Kroyf barely touches it.', .94),
    (17.03, 18.96, 'The ball rolls across the grass.', .96),
    (19.28, 22.32, 'Olsen runs in, and the goalkeeper comes out to meet him.', 1.04),
    (23.30, 26.31, 'But Olsen rolls it straight back to Kroyf.', .97),
    (27.31, 29.17, 'Now the keeper is stranded.', .98),
    (29.25, 31.10, 'The goal is wide open.', .91),
    (31.28, 31.88, 'The trick?', 1.03),
    (31.92, 33.46, 'The first pass moves forward.', 1.03),
    (33.51, 35.96, 'Olsen touches it before Kroyf plays it again.', 1.04),
    (36.11, 36.98, 'Two passes.', .94),
    (37.15, 38.27, 'One tap-in.', .96),
    (38.43, 39.89, 'From a penalty.', .91),
]

def ffmpeg(args, data):
    return subprocess.run(['ffmpeg', '-v', 'error', *args], input=data,
                          capture_output=True, check=True).stdout

model = Kokoro(str(ASSETS / 'kokoro.onnx'), str(ASSETS / 'voices.bin'))
voice = 'am_michael'
track = np.zeros(RATE * 40, dtype=np.float32)
for start, stop, line, speed in READ:
    samples, sr = model.create(line, voice=voice, speed=speed, lang='en-us')
    active = np.flatnonzero(np.abs(samples) > .006)
    samples = samples[max(0, active[0] - sr // 55):active[-1] + sr // 26]
    length = len(samples) / sr
    tempo = max(1., length / (stop - start - .018))
    if tempo > 1.16:
        samples, sr = model.create(line, voice=voice, speed=speed * (tempo / 1.08), lang='en-us')
        active = np.flatnonzero(np.abs(samples) > .006)
        samples = samples[max(0, active[0] - sr // 55):active[-1] + sr // 26]
        length = len(samples) / sr
        tempo = max(1., length / (stop - start - .018))
    data = ffmpeg(['-f','f32le','-ar',str(sr),'-ac','1','-i','-',
                   '-af',f'atempo={tempo:.6f}', '-ar',str(RATE), '-f','f32le','-'],
                  samples.astype('<f4').tobytes())
    samples = np.frombuffer(data, dtype='<f4').copy()
    edge = RATE // 180
    samples[:edge] *= np.linspace(0, 1, edge)
    samples[-edge:] *= np.linspace(1, 0, edge)
    at = round(start * RATE)
    assert at + len(samples) <= round(stop * RATE) + RATE // 40, line
    track[at:at+len(samples)] = samples
    print(f'{start:.2f} to {start + len(samples)/RATE:.2f} | {line} | tempo {tempo:.2f}', flush=True)
wavfile.write(sys.argv[1], RATE, track)
