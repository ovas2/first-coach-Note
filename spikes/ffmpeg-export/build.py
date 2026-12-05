"""
앱이 할 일을 흉내 낸 내보내기 스크립트:
클립 설명(JSON) -> FFmpeg 필터 그래프 -> mp4.
- 입력 앞 -ss 로 클립 근처로 바로 이동 (4.5GB 파일도 처음부터 읽지 않음)
- 구간을 [보통 / 슬로우 / 정지 그림]으로 나눠 이어 붙임
- 자막·클립 이름은 '출력 시간'으로 바꿔 PNG를 덮어씀
"""
import json, subprocess, sys, time
SRC = sys.argv[1]; OUT = sys.argv[2]; ENC = sys.argv[3] if len(sys.argv) > 3 else 'libx264'
OFF = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0; PD = sys.argv[5] if len(sys.argv) > 5 else ''
clip = dict(a=OFF+12.0, b=OFF+23.0, fps=30,
            slows=[dict(a=OFF+15.0, b=OFF+18.0, rate=0.5)],
            keys=[dict(t=OFF+20.0, dur=2.0, png=PD+'key.png')],
            caps=[dict(a=OFF+13.0, b=OFF+17.0, png=PD+'cap.png')],
            label=PD+'label.png')

# 1) 원본 시간 -> 구간 목록
cuts = sorted({clip['a'], clip['b'], *[x for s in clip['slows'] for x in (s['a'], s['b'])], *[k['t'] for k in clip['keys']]})
cuts = [c for c in cuts if clip['a'] <= c <= clip['b']]
segs = []
for i in range(len(cuts) - 1):
    a, b = cuts[i], cuts[i + 1]
    for k in clip['keys']:
        if abs(k['t'] - a) < 1e-6: segs.append(dict(kind='hold', t=a, dur=k['dur'], png=k['png']))
    r = next((s['rate'] for s in clip['slows'] if s['a'] <= a and b <= s['b']), 1.0)
    segs.append(dict(kind='play', a=a, b=b, rate=r))

# 2) 원본 시간 -> 출력 시간 변환 (자막 위치 계산용)
def out_t(t):
    o = 0.0
    for s in segs:
        if s['kind'] == 'hold':
            if t > s['t'] + 1e-6: o += s['dur']
            continue
        if t <= s['a']: break
        o += (min(t, s['b']) - s['a']) / s['rate']
    return o

# 3) 필터 그래프
inputs = ['-ss', str(clip['a']), '-to', str(clip['b']), '-i', SRC]   # 입력 0: 클립 근처만 읽기
pngs = []
def png_in(p):                                                        # 덮어쓸 때마다 PNG 입력을 하나씩 (같은 입력을 두 번 쓰지 않음)
    pngs.append(p); inputs.extend(['-loop', '1', '-i', p])
    return len(pngs)                                                  # 입력 번호 (0번 = 원본 영상)

A0 = clip['a']; fps = clip['fps']; n = len(segs); f = []
f.append(f"[0:v]split={n}" + ''.join(f'[vs{i}]' for i in range(n)))   # fps 필터 없이 원본 프레임 시간 그대로
f.append(f"[0:a]aresample=48000,asplit={n}" + ''.join(f'[as{i}]' for i in range(n)))
for i, s in enumerate(segs):
    if s['kind'] == 'play':
        a, b, r = s['a'] - A0, s['b'] - A0, s['rate']
        f.append(f"[vs{i}]trim=start={a}:end={b},setpts=(PTS-STARTPTS)/{r}[v{i}]")
        tempo = ''
        x = r
        while x < 0.5: tempo += 'atempo=0.5,'; x /= 0.5          # atempo 는 0.5 이상만 → 여러 번
        tempo += f'atempo={x}'
        f.append(f"[as{i}]atrim=start={a}:end={b},asetpts=PTS-STARTPTS,{tempo}[a{i}]")
    else:  # 정지 그림: 그 프레임 하나를 dur 초 동안 + 그림 PNG, 소리는 무음
        t = s['t'] - A0; k = png_in(s['png'])
        f.append(f"[vs{i}]trim=start={t - 1/fps + 0.0005}:end={t + 0.0005},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={s['dur']},trim=duration={s['dur']}[h{i}]")
        f.append(f"[{k}:v]trim=duration={s['dur']},format=rgba[k{i}]")
        f.append(f"[h{i}][k{i}]overlay=0:0:shortest=1[v{i}]")
        f.append(f"[as{i}]atrim=start=0:end=0.001,asetpts=PTS-STARTPTS,apad=whole_dur={s['dur']}[a{i}]")
f.append(''.join(f'[v{i}][a{i}]' for i in range(n)) + f"concat=n={n}:v=1:a=1[cv][ca]")
last = 'cv'
for j, c in enumerate(clip['caps']):
    k = png_in(c['png']); t0, t1 = out_t(c['a']), out_t(c['b'])
    f.append(f"[{last}][{k}:v]overlay=0:0:shortest=1:enable='between(t,{t0:.3f},{t1:.3f})'[c{j}]"); last = f'c{j}'
k = png_in(clip['label'])
f.append(f"[{last}][{k}:v]overlay=0:0:shortest=1,format=yuv420p[ov]")
graph = ';\n'.join(f)
open('graph.txt', 'w').write(graph)

enc = {'libx264': ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20'],
       'h264_mf':  ['-c:v', 'h264_mf', '-b:v', '8M']}[ENC]
cmd = ['ffmpeg', '-y', '-hide_banner', '-loglevel', 'error', *inputs, '-filter_complex_script', 'graph.txt',
       '-map', '[ov]', '-map', '[ca]', *enc, '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', OUT]
t = time.time(); subprocess.run(cmd, check=True); el = time.time() - t
exp = sum(s['dur'] if s['kind'] == 'hold' else (s['b'] - s['a']) / s['rate'] for s in segs)
print(json.dumps(dict(segments=segs, caption_out=[round(out_t(OFF+13), 3), round(out_t(OFF+17), 3)], expected_len=exp, encode_sec=round(el, 2))))
